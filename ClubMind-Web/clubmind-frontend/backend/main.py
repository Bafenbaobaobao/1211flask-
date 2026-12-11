from __future__ import annotations

import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agents import orchestrate_plan, get_run_detail, ensure_agent_tables
from daily_planner import generate_daily_summary, start_scheduler
from llm_client import post_chat_completion
from tts import synthesize_speech
from fastapi.responses import FileResponse

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = os.getenv("DATABASE_PATH", str(DATA_DIR / "clubmind.db"))
APP_NAME = os.getenv("APP_NAME", "ClubMind AI API")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))

# --- QQ 协议端定位 ---
# main.py 在 clubmind-frontend/backend 下，往上两级才是项目根 clubmind/
# 以前这里写死了别人机器的 C:\Users\user\.dsh\... 路径，导致二维码接口永远 404
PROJECT_ROOT = BASE_DIR.parents[1]
QR_STALE_SECONDS = 300  # 二维码超过 5 分钟认为可能过期

# 2026-11 起改用 NapCatQQ：本地注入 QQNT，不需要 Lagrange 的中央 SignServer。
# 一键包必须放在纯英文路径，中文目录会导致 QQ/NapCat 启动失败。
NAPCAT_DIR = Path(os.getenv("NAPCAT_DIR", r"D:\ClubMindQQ"))
WEBUI_URL = os.getenv("NAPCAT_WEBUI_URL", "http://127.0.0.1:6099/webui")


def lagrange_dir() -> Path:
    """旧协议端目录，保留仅为兼容 /api/bot/qrcode（不再用于登录）"""
    override = os.getenv("LAGRANGE_DIR", "").strip()
    if override:
        return Path(override)
    return (PROJECT_ROOT / "LagrangeOneBot" / "Lagrange.OneBot" / "bin" /
            "Release" / "net9.0" / "win-x64" / "publish")


def find_qr_png() -> Path | None:
    """兼容旧版：目录里若还有 qr-*.png 仍可返回"""
    directory = lagrange_dir()
    if not directory.is_dir():
        return None
    files = {p for pattern in ("qr-*.png", "qr_*.png", "*qrcode*.png")
             for p in directory.glob(pattern) if p.is_file()}
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def napcat_config_dir() -> Path | None:
    """找到一键包生成的 NapCat.*.Shell/config 目录"""
    if not NAPCAT_DIR.is_dir():
        return None
    for d in sorted(NAPCAT_DIR.glob("NapCat.*.Shell")):
        cfg = d / "config"
        if cfg.is_dir():
            return cfg
    return None


def webui_url_with_token() -> str:
    """从 config/webui.json 读 token，拼出可直接免登录打开的 WebUI 地址"""
    cfg = napcat_config_dir()
    if cfg:
        try:
            token = (json.loads((cfg / "webui.json").read_text(encoding="utf-8"))
                     .get("token") or "").strip()
            if token:
                sep = "&" if "?" in WEBUI_URL else "?"
                return f"{WEBUI_URL}{sep}token={token}"
        except Exception:
            pass
    return WEBUI_URL


_webui_probe = {"at": 0.0, "ok": None, "detail": ""}


def probe_webui() -> dict:
    """探测 NapCat WebUI（默认 6099）是否在线，30 秒缓存"""
    now = time.time()
    if now - _webui_probe["at"] < 30 and _webui_probe["ok"] is not None:
        return {"ok": _webui_probe["ok"], "detail": _webui_probe["detail"]}
    try:
        resp = httpx.get(WEBUI_URL, timeout=3)
        ok, detail = resp.status_code < 500, f"HTTP {resp.status_code}"
    except Exception as exc:
        ok, detail = False, f"未启动（{type(exc).__name__}）"
    _webui_probe.update({"at": now, "ok": ok, "detail": detail})
    return {"ok": ok, "detail": detail}

app = FastAPI(title=APP_NAME, version="0.7.0", description="ClubMind AI 社团管理与多 Agent 编排 API")
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if x.strip()]
# 手机/局域网访问网页时 Origin 是 http://172.20.10.x:3000 这类动态地址，
# 白名单写死会直接被浏览器 CORS 拦掉；这里放行本机与常见内网网段（任意端口）。
CORS_ORIGIN_REGEX = os.getenv(
    "CORS_ORIGIN_REGEX",
    r"https?://(localhost|127\.0\.0\.1|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})(:\d{1,5})?",
)
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_origin_regex=CORS_ORIGIN_REGEX,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str):
    """轻量迁移：老库缺列时补上，避免改动已有数据"""
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_db():
    with db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS clubs (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          category TEXT DEFAULT '艺术类', profile_json TEXT DEFAULT '{}',
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS members (
          id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL,
          name TEXT NOT NULL, department TEXT DEFAULT '', role TEXT DEFAULT '成员',
          interests_json TEXT DEFAULT '[]', skills_json TEXT DEFAULT '[]',
          consent_scope TEXT DEFAULT '社团管理可见', updated_at TEXT NOT NULL,
          FOREIGN KEY(club_id) REFERENCES clubs(id)
        );
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL,
          title TEXT NOT NULL, description TEXT DEFAULT '', event_date TEXT,
          venue TEXT DEFAULT '', status TEXT DEFAULT '策划中',
          budget REAL DEFAULT 0, created_at TEXT NOT NULL,
          FOREIGN KEY(club_id) REFERENCES clubs(id)
        );
        CREATE TABLE IF NOT EXISTS tasks (
          id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL,
          title TEXT NOT NULL, owner TEXT DEFAULT '', due_date TEXT,
          status TEXT DEFAULT '待处理', source TEXT DEFAULT '',
          related_event_id INTEGER, created_at TEXT NOT NULL,
          FOREIGN KEY(club_id) REFERENCES clubs(id),
          FOREIGN KEY(related_event_id) REFERENCES events(id)
        );
        CREATE TABLE IF NOT EXISTS records (
          id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL,
          section TEXT NOT NULL, title TEXT NOT NULL, subtitle TEXT DEFAULT '',
          status TEXT DEFAULT '', record_date TEXT, owner TEXT DEFAULT '',
          tag TEXT DEFAULT '', source TEXT DEFAULT '', created_at TEXT NOT NULL,
          FOREIGN KEY(club_id) REFERENCES clubs(id)
        );
        CREATE TABLE IF NOT EXISTS memories (
          id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL,
          occurred_at TEXT NOT NULL, category TEXT NOT NULL, title TEXT NOT NULL,
          summary TEXT NOT NULL, source TEXT DEFAULT '', tags_json TEXT DEFAULT '[]',
          related_type TEXT DEFAULT '', related_id INTEGER,
          FOREIGN KEY(club_id) REFERENCES clubs(id)
        );
        CREATE TABLE IF NOT EXISTS conversations (
          id TEXT PRIMARY KEY, club_id INTEGER NOT NULL, title TEXT DEFAULT '',
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
          FOREIGN KEY(club_id) REFERENCES clubs(id)
        );
        CREATE TABLE IF NOT EXISTS messages (
          id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL,
          role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL,
          FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS pending_actions (
          id TEXT PRIMARY KEY, club_id INTEGER NOT NULL, conversation_id TEXT NOT NULL,
          action_type TEXT NOT NULL, payload_json TEXT NOT NULL,
          status TEXT DEFAULT 'pending', created_at TEXT NOT NULL,
          FOREIGN KEY(club_id) REFERENCES clubs(id)
        );
        CREATE INDEX IF NOT EXISTS idx_memories_club_time ON memories(club_id, occurred_at DESC);
        CREATE INDEX IF NOT EXISTS idx_records_club_section ON records(club_id, section);
        CREATE INDEX IF NOT EXISTS idx_tasks_club_due ON tasks(club_id, due_date);
        """)
        # 会话/消息记录来源端口，便于三端共享同一份对话记忆
        ensure_column(conn, "conversations", "channel", "TEXT DEFAULT 'web'")
        ensure_column(conn, "messages", "channel", "TEXT DEFAULT 'web'")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_conversations_updated ON conversations(club_id, updated_at DESC)")
        ensure_agent_tables(conn)
        row = conn.execute("SELECT id FROM clubs WHERE id=1").fetchone()
        if not row:
            conn.execute("INSERT INTO clubs(id,name,category,profile_json,created_at) VALUES(1,?,?,?,?)",
                         ("音乐剧社", "艺术类", json.dumps({"domain":"音乐剧","campus":"高校"}), now_iso()))


@app.on_event("startup")
def startup():
    init_db()


@app.on_event("startup")
async def _boot_sched():
    start_scheduler()


class EventCreate(BaseModel):
    club_id: int = 1
    title: str = Field(min_length=1, max_length=160)
    description: str = ""
    event_date: str | None = None
    venue: str = ""
    budget: float = 0


class MemberCreate(BaseModel):
    club_id: int = 1
    name: str
    department: str = ""
    role: str = "成员"
    interests: list[str] = []
    skills: list[str] = []
    consent_scope: str = "社团管理可见"


class ChatRequest(BaseModel):
    club_id: int = 1
    conversation_id: str | None = None
    message: str = Field(min_length=1, max_length=8000)
    confirm_action_id: str | None = None
    channel: str = "web"  # web / miniprogram / qq，三端共用记忆时标注来源


class MemoryCreate(BaseModel):
    club_id: int = 1
    title: str = Field(min_length=1, max_length=160)
    summary: str = ""
    category: str = "上传资料"
    source: str = "网页端"
    tags: list[str] = []


class RecordCreate(BaseModel):
    club_id: int = 1
    section: str
    title: str
    subtitle: str = ""
    status: str = ""
    record_date: str | None = None
    owner: str = ""
    tag: str = ""
    source: str = ""


def add_memory(conn: sqlite3.Connection, club_id: int, category: str, title: str,
               summary: str, source: str, tags: list[str], related_type: str = "", related_id: int | None = None):
    conn.execute("""INSERT INTO memories(club_id,occurred_at,category,title,summary,source,tags_json,related_type,related_id)
                    VALUES(?,?,?,?,?,?,?,?,?)""",
                 (club_id, now_iso(), category, title, summary, source, json.dumps(tags, ensure_ascii=False), related_type, related_id))


def create_event_bundle(conn: sqlite3.Connection, club_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    event_date = payload.get("event_date") or (datetime.now().date() + timedelta(days=14)).isoformat()
    cur = conn.execute("""INSERT INTO events(club_id,title,description,event_date,venue,status,budget,created_at)
                          VALUES(?,?,?,?,?,?,?,?)""",
                       (club_id, payload["title"], payload.get("description", ""), event_date,
                        payload.get("venue", ""), "策划中", float(payload.get("budget", 0)), now_iso()))
    event_id = cur.lastrowid
    related = [
        ("finance", f"{payload['title']}｜预算与采购核对", "由活动创建自动生成，请补充预算并提交审批", "待审批", "财务负责人", "活动预算"),
        ("collaboration", f"{payload['title']}｜活动预告与宣传", "由活动创建自动生成，请确认宣传渠道与发布时间", "草稿", "宣传部", "活动宣传"),
    ]
    for section, title, subtitle, status, owner, tag in related:
        conn.execute("""INSERT INTO records(club_id,section,title,subtitle,status,record_date,owner,tag,source,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?)""",
                     (club_id, section, title, subtitle, status, event_date, owner, tag, payload["title"], now_iso()))
    task_titles = [
        (f"核对「{payload['title']}」预算与采购需求", "财务负责人"),
        (f"准备「{payload['title']}」活动宣传内容", "宣传部"),
    ]
    for title, owner in task_titles:
        conn.execute("""INSERT INTO tasks(club_id,title,owner,due_date,status,source,related_event_id,created_at)
                        VALUES(?,?,?,?,?,?,?,?)""",
                     (club_id, title, owner, event_date, "待处理", "活动管理自动关联", event_id, now_iso()))
    add_memory(conn, club_id, "活动决策", f"创建活动：{payload['title']}",
               "活动已创建，并自动关联预算采购、宣传准备与待办任务。补充说明：" + (payload.get("description") or "暂无"),
               "活动管理 Agent", ["活动", "跨模块联动", "待执行"], "event", event_id)
    return {"event_id": event_id, "title": payload["title"], "event_date": event_date,
            "generated_records": 2, "generated_tasks": 2, "memory_created": True}


def load_history(conn: sqlite3.Connection, conversation_id: str, limit: int = 12) -> list[dict[str, str]]:
    """当前会话的历史轮次（按时间正序）。在插入本轮用户消息之前调用。"""
    rows = conn.execute(
        "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
        (conversation_id, limit)).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def cross_channel_context(conn: sqlite3.Connection, club_id: int,
                          exclude_conversation: str, max_convs: int = 3, turns: int = 4) -> str:
    """近期其他会话/端口的对话要点：网页新建会话、小程序、QQ 群都能接上之前的上下文。"""
    convs = conn.execute(
        "SELECT id, title, channel, updated_at FROM conversations "
        "WHERE club_id=? AND id<>? ORDER BY updated_at DESC LIMIT ?",
        (club_id, exclude_conversation, max_convs)).fetchall()
    lines: list[str] = []
    for conv in convs:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
            (conv["id"], turns)).fetchall()
        if not rows:
            continue
        brief = " / ".join(
            ("用户" if r["role"] == "user" else "ClubMind") + "：" +
            re.sub(r"\s+", " ", r["content"])[:150]
            for r in reversed(rows))
        channel_label = {"web": "网页端", "miniprogram": "小程序", "qq": "QQ 群"}.get(
            conv["channel"] or "web", conv["channel"] or "网页端")
        lines.append(f"- [{str(conv['updated_at'])[:10]} · {channel_label}] {brief}")
    if not lines:
        return ""
    return ("近期其他会话/端口的对话记录（用于理解跨端上下文，引用时说明是历史对话，"
            "不要当作已确认的新事实）：\n" + "\n".join(lines))


def history_messages(history: list[dict[str, str]], limit: int = 10) -> list[dict[str, str]]:
    """压进 LLM 的历史消息，单条截断防止上下文膨胀"""
    return [{"role": h["role"], "content": h["content"][:1200]} for h in history[-limit:]]


def history_text(history: list[dict[str, str]], limit: int = 6) -> str:
    if not history:
        return ""
    return "\n".join(
        ("用户" if h["role"] == "user" else "ClubMind") + "：" +
        re.sub(r"\s+", " ", h["content"])[:300]
        for h in history[-limit:])


def find_relevant_memories(conn: sqlite3.Connection, club_id: int, query: str, limit: int = 8):
    """滑窗 2-gram 评分检索：整句连续汉字切双字滑窗，解决原版整句匹配永远 miss 的问题"""
    segs = re.findall(r"[一-鿿]{2,}|[A-Za-z0-9]{3,}", query)
    grams = set()
    for seg in segs:
        if re.match(r"[A-Za-z0-9]", seg):
            grams.add(seg.lower())
        else:
            grams.add(seg)
            for i in range(len(seg) - 1):
                grams.add(seg[i:i + 2])
    stop = {"我们", "什么", "怎么样", "如何", "还有", "哪些", "讨论了", "一下", "看看", "请问", "是不是", "有没有"}
    grams = {g for g in grams if g not in stop and len(g.strip()) >= 2}
    rows = conn.execute("SELECT * FROM memories WHERE club_id=? ORDER BY occurred_at DESC LIMIT 200", (club_id,)).fetchall()
    scored = []
    for row in rows:
        text = (row["title"] + " " + row["summary"] + " " + row["category"] + " "
                + row["tags_json"] + " " + row["source"]).lower()
        score = sum(1 for g in grams if g in text)
        if score:
            scored.append((score, row))
    scored.sort(key=lambda x: (x[0], x[1]["occurred_at"]), reverse=True)
    return [{"id": r["id"], "occurred_at": r["occurred_at"], "category": r["category"],
             "title": r["title"], "summary": r["summary"], "source": r["source"],
             "tags": json.loads(r["tags_json"])} for _, r in scored[:limit]]


def find_relevant_knowledge(conn: sqlite3.Connection, club_id: int, query: str, limit: int = 4):
    """知识库检索：与记忆检索同源的滑窗 2-gram 评分"""
    segs = re.findall(r"[一-鿿]{2,}|[A-Za-z0-9]{3,}", query)
    grams = set()
    for seg in segs:
        if re.match(r"[A-Za-z0-9]", seg):
            grams.add(seg.lower())
        else:
            grams.add(seg)
            for i in range(len(seg) - 1):
                grams.add(seg[i:i + 2])
    stop = {"什么", "怎么", "如何", "请问", "一下", "哪些", "了解", "介绍", "告诉", "想要", "帮我"}
    grams = {g for g in grams if g not in stop and len(g.strip()) >= 2}
    rows = conn.execute("SELECT * FROM knowledge WHERE club_id=? ORDER BY id", (club_id,)).fetchall()
    scored = []
    for row in rows:
        text = (row["title"] + " " + row["content"] + " " + row["category"] + " " + row["tags_json"]).lower()
        score = sum(1 for g in grams if g in text)
        if score:
            scored.append((score, row))
    scored.sort(key=lambda x: -x[0])
    return [{"id": r["id"], "title": r["title"], "category": r["category"], "content": r["content"],
             "tags": json.loads(r["tags_json"]), "source": r["source"]} for _, r in scored[:limit]]


async def call_llm(messages: list[dict[str, str]]) -> str | None:
    if not LLM_API_KEY or not LLM_BASE_URL:
        return None
    url = LLM_BASE_URL + "/chat/completions"
    headers = {"Authorization": f"Bearer {LLM_API_KEY}", "Content-Type": "application/json"}
    body = {"model": LLM_MODEL, "messages": messages, "temperature": 0.25}
    try:
        data = await post_chat_completion(url, headers, body, LLM_TIMEOUT)
        return data["choices"][0]["message"]["content"]
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"模型服务调用失败：{type(exc).__name__}: {exc}") from exc


def classify_request(text: str) -> str:
    if re.search(r"确认|执行|就这么办|同意创建", text) and re.search(r"活动|交流会|工作坊|演出|讲座", text):
        return "confirm_event"
    if re.search(r"策划|组织|创建|安排", text) and re.search(r"活动|交流会|工作坊|演出|讲座", text):
        return "plan_event"
    if re.search(r"什么是|怎么练|怎么排|怎么写|怎么报|怎么申请|如何练|如何布|流程|规范|制度|技巧|区别|书单|片单|清单|SOP|报销|灯光|音控|化妆|唱法|舞步|教程|知识点", text):
        return "knowledge"
    if re.search(r"回顾|之前|上次|前天|昨天|历史", text):
        return "memory_search"
    if re.search(r"成员|兴趣|技能|报名", text):
        return "member_lookup"
    return "general"


@app.get("/api/health")
def health():
    with db() as conn:
        count = conn.execute("SELECT COUNT(*) n FROM clubs").fetchone()["n"]
    return {"status": "ok", "service": APP_NAME, "database": "sqlite", "clubs": count,
            "llm_configured": bool(LLM_API_KEY and LLM_BASE_URL), "time": now_iso()}


@app.get("/api/bot/qrcode")
def bot_qrcode():
    """兼容旧接口：NapCat 的登录二维码在 WebUI 里，不再落地成 png。
    若旧 Lagrange 目录还残留 qr-*.png，这里仍会返回。"""
    qr = find_qr_png()
    if qr is None:
        raise HTTPException(404,
            f"NapCatQQ 的登录二维码在 WebUI 里，请打开 {webui_url_with_token()} 扫码；"
            f"或运行 start_qq_login.bat 自动打开")
    return FileResponse(str(qr), media_type="image/png",
                        headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.get("/api/bot/status")
def bot_status():
    """QQ 机器人接入状态：探 NapCat 的 OneBot WS 端口 / WebUI + 读 bot 配置"""
    import socket
    import os
    ws_url = os.environ.get("NAPCAT_WS", "ws://127.0.0.1:3001")
    m = re.match(r"ws://([^:/]+):(\d+)", ws_url)
    host, port = (m.group(1), int(m.group(2))) if m else ("127.0.0.1", 3001)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1.5)
    try:
        sock.connect((host, port))
        ws_online = True
    except Exception:
        ws_online = False
    finally:
        sock.close()
    qq_number = ""
    try:
        with open(PROJECT_ROOT / "qq_bot.env", "r", encoding="utf-8") as f:
            for line in f:
                if line.strip().startswith("QQ_NUMBER="):
                    qq_number = line.split("=", 1)[1].strip()
    except Exception:
        pass

    qr = find_qr_png()
    qr_age = int(time.time() - qr.stat().st_mtime) if qr else None
    webui = probe_webui()
    cfg = napcat_config_dir()
    return {"ws_url": ws_url, "ws_host": host, "ws_port": port, "ws_online": ws_online,
            "bot_qq": qq_number, "trigger": "@小蓝 或消息里带「小蓝」",
            "voice": "回复自动附 Dylan 京腔语音", "daily_push": "每天 08:00 后自动推晨报到配置的群",
            "protocol": "NapCatQQ",
            "webui_url": webui_url_with_token(),
            "webui_online": webui["ok"],
            "webui_detail": webui["detail"],
            "napcat_dir": str(NAPCAT_DIR),
            "napcat_installed": cfg is not None,
            "napcat_config_dir": str(cfg) if cfg else "",
            "qr_available": qr is not None,
            "qr_file": str(qr) if qr else "",
            "qr_dir": str(cfg) if cfg else str(NAPCAT_DIR),
            "qr_age_seconds": qr_age,
            "qr_stale": qr_age is None or qr_age > QR_STALE_SECONDS,
            "sign_server": "",
            "sign_server_ok": None,
            "sign_server_detail": "已改用 NapCatQQ，无需中央签名服务"}


@app.get("/api/knowledge")
def list_knowledge(club_id: int = 1, q: str = "", limit: int = 50):
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS knowledge(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            club_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '基础知识',
            content TEXT NOT NULL,
            tags_json TEXT NOT NULL DEFAULT '[]',
            source TEXT,
            created_at TEXT)""")
        if q:
            return find_relevant_knowledge(conn, club_id, q, limit)
        rows = conn.execute("SELECT * FROM knowledge WHERE club_id=? ORDER BY category,id LIMIT ?",
                            (club_id, min(limit, 200))).fetchall()
        return [{"id": r["id"], "title": r["title"], "category": r["category"], "content": r["content"],
                 "tags": json.loads(r["tags_json"]), "source": r["source"]} for r in rows]


@app.get("/api/clubs/{club_id}")
def get_club(club_id: int):
    with db() as conn:
        row = conn.execute("SELECT * FROM clubs WHERE id=?", (club_id,)).fetchone()
        if not row: raise HTTPException(404, "社团不存在")
        return dict(row)


@app.get("/api/events")
def list_events(club_id: int = 1):
    with db() as conn:
        rows = conn.execute("SELECT * FROM events WHERE club_id=? ORDER BY event_date DESC,id DESC", (club_id,)).fetchall()
        return [dict(r) for r in rows]


@app.post("/api/events")
def create_event(data: EventCreate):
    with db() as conn:
        result = create_event_bundle(conn, data.club_id, data.model_dump())
        return {"ok": True, **result}


@app.get("/api/members")
def list_members(club_id: int = 1):
    with db() as conn:
        rows = conn.execute("SELECT * FROM members WHERE club_id=? ORDER BY name", (club_id,)).fetchall()
        return [{**dict(r), "interests": json.loads(r["interests_json"]), "skills": json.loads(r["skills_json"])} for r in rows]


@app.post("/api/members")
def create_member(data: MemberCreate):
    with db() as conn:
        cur = conn.execute("""INSERT INTO members(club_id,name,department,role,interests_json,skills_json,consent_scope,updated_at)
                              VALUES(?,?,?,?,?,?,?,?)""",
                           (data.club_id,data.name,data.department,data.role,json.dumps(data.interests,ensure_ascii=False),
                            json.dumps(data.skills,ensure_ascii=False),data.consent_scope,now_iso()))
        add_memory(conn,data.club_id,"成员动态",f"新增成员：{data.name}",
                   f"部门：{data.department or '未填写'}；兴趣：{'、'.join(data.interests) or '未填写'}",
                   "成员管理",["成员档案","新增"],"member",cur.lastrowid)
        return {"ok":True,"member_id":cur.lastrowid}


@app.get("/api/records")
def list_records(section: str | None = None, club_id: int = 1):
    with db() as conn:
        if section:
            rows=conn.execute("SELECT * FROM records WHERE club_id=? AND section=? ORDER BY id DESC",(club_id,section)).fetchall()
        else:
            rows=conn.execute("SELECT * FROM records WHERE club_id=? ORDER BY id DESC",(club_id,)).fetchall()
        return [dict(r) for r in rows]


@app.post("/api/records")
def create_record(data: RecordCreate):
    with db() as conn:
        cur=conn.execute("""INSERT INTO records(club_id,section,title,subtitle,status,record_date,owner,tag,source,created_at)
                            VALUES(?,?,?,?,?,?,?,?,?,?)""",
                         (data.club_id,data.section,data.title,data.subtitle,data.status,data.record_date,data.owner,data.tag,data.source,now_iso()))
        add_memory(conn,data.club_id,"业务记录",f"新增记录：{data.title}",data.subtitle,data.section,[data.section,data.tag],"record",cur.lastrowid)
        return {"ok":True,"record_id":cur.lastrowid}


@app.get("/api/memories")
def list_memories(club_id: int = 1, q: str = "", limit: int = 50):
    with db() as conn:
        if q:
            return find_relevant_memories(conn,club_id,q,min(limit,100))
        rows=conn.execute("SELECT * FROM memories WHERE club_id=? ORDER BY occurred_at DESC LIMIT ?",(club_id,min(limit,100))).fetchall()
        return [{"id":r["id"],"occurred_at":r["occurred_at"],"category":r["category"],"title":r["title"],
                 "summary":r["summary"],"source":r["source"],"tags":json.loads(r["tags_json"])} for r in rows]


@app.post("/api/memories")
def create_memory(data: MemoryCreate):
    """三端通用上传入口：小程序/QQ/网页写入的资料都会进入同一张时间轴记忆表"""
    with db() as conn:
        cur = conn.execute(
            """INSERT INTO memories(club_id,occurred_at,category,title,summary,source,tags_json,related_type,related_id)
               VALUES(?,?,?,?,?,?,?,'',NULL)""",
            (data.club_id, now_iso(), data.category, data.title, data.summary or data.title,
             data.source, json.dumps(data.tags, ensure_ascii=False)))
        return {"ok": True, "memory_id": cur.lastrowid}


@app.delete("/api/memories/sync-test")
def delete_sync_test_memories():
    """三端同步检查台专用：只清理自检产生的「[同步测试]」记录，不动真实数据。"""
    with db() as conn:
        cur = conn.execute("DELETE FROM memories WHERE title LIKE ?", ("[同步测试]%",))
        return {"ok": True, "deleted": cur.rowcount}


@app.get("/api/tasks")
def list_tasks(club_id: int = 1):
    with db() as conn:
        rows=conn.execute("SELECT * FROM tasks WHERE club_id=? ORDER BY due_date,id DESC",(club_id,)).fetchall()
        return [dict(r) for r in rows]


@app.post("/api/assistant/chat")
async def assistant_chat(data: ChatRequest):
    channel = (data.channel or "web").strip()[:32]
    conversation_id = data.conversation_id or str(uuid.uuid4())
    with db() as conn:
        # 记忆：先取本会话历史 + 其他端口近期对话，再写入本轮用户消息
        history = load_history(conn, conversation_id)
        cross_ctx = cross_channel_context(conn, data.club_id, conversation_id)
        hist_msgs = history_messages(history)
        ctx_tail = ("\n\n" + cross_ctx) if cross_ctx else ""
        memory_report = {"history_turns": len(hist_msgs) // 2, "cross_channel": bool(cross_ctx)}

        existing = conn.execute("SELECT id FROM conversations WHERE id=?", (conversation_id,)).fetchone()
        if not existing:
            conn.execute("INSERT INTO conversations(id,club_id,title,channel,created_at,updated_at) VALUES(?,?,?,?,?,?)",
                         (conversation_id,data.club_id,data.message[:60],channel,now_iso(),now_iso()))
        else:
            conn.execute("UPDATE conversations SET channel=? WHERE id=?", (channel, conversation_id))
        conn.execute("INSERT INTO messages(conversation_id,role,content,channel,created_at) VALUES(?,?,?,?,?)",
                     (conversation_id,"user",data.message,channel,now_iso()))

        pending_id = data.confirm_action_id
        if not pending_id and re.search(r"确认创建|确认执行|同意创建|就这么办", data.message):
            pending_row = conn.execute("SELECT id FROM pending_actions WHERE conversation_id=? AND club_id=? AND status='pending' ORDER BY created_at DESC LIMIT 1",
                                       (conversation_id,data.club_id)).fetchone()
            pending_id = pending_row["id"] if pending_row else None
        if pending_id:
            action = conn.execute("SELECT * FROM pending_actions WHERE id=? AND club_id=? AND status='pending'",
                                  (pending_id,data.club_id)).fetchone()
            if not action:
                raise HTTPException(404,"待确认操作不存在或已处理")
            payload=json.loads(action["payload_json"])
            result=create_event_bundle(conn,data.club_id,payload)
            conn.execute("UPDATE pending_actions SET status='executed' WHERE id=?",(pending_id,))
            reply=f"已确认并创建「{result['title']}」。活动、预算核对、宣传草稿、两项待办和时间轴记忆均已写入数据库。活动日期：{result['event_date']}。请继续补充场地、参与人数和预算。"
            conn.execute("INSERT INTO messages(conversation_id,role,content,channel,created_at) VALUES(?,?,?,?,?)",
                         (conversation_id,"assistant",reply,channel,now_iso()))
            return {"conversation_id":conversation_id,"reply":reply,"executed":True,"workflow":result,
                    "memory":memory_report}

        intent=classify_request(data.message)
        memories=find_relevant_memories(conn,data.club_id,data.message)
        if intent=="plan_event":
            orch = await orchestrate_plan(conn, data.club_id, conversation_id, data.message, memories,
                                          history=history, cross_context=cross_ctx)
            reply = orch["reply"]
            result={"intent":intent,"run_id":orch["run_id"],"pipeline":orch["pipeline"],
                    "plan":orch["payload"],"confirmation_required":True,
                    "pending_action_id":orch["pending_action_id"],"memories_used":memories}
        elif intent=="memory_search":
            llm_reply=None
            if memories:
                try:
                    rows_txt = ["- 时间:{}, 类型:{}, 标题:{}, 内容:{}, 来源:{}".format(
                        m["occurred_at"], m["category"], m["title"], m["summary"], m["source"])
                        for m in memories[:8]]
                    ctx = "\n".join(rows_txt)
                    llm_reply=await call_llm([
                        {"role":"system","content":"你是高校社团管理助手 ClubMind 的记忆问答模块。基于下方检索到的社团长期记忆回答用户问题。硬性要求：①每条事实必须带上发生日期和来源；②只使用记忆里有的信息，记忆里没有的明确说未找到，严禁编造；③语气自然简洁，先给答案再给出处。④可以结合本会话历史理解「上次」「刚才」等指代。" + ctx_tail},
                        *hist_msgs,
                        {"role":"user","content":"问题："+data.message+"\n\n检索到的记忆：\n"+ctx}])
                except Exception:
                    llm_reply=None
            if llm_reply:
                reply=llm_reply
            elif memories:
                reply=("我在社团长期记忆中找到以下相关记录：\n" + "\n".join(
                    [f"• {m['occurred_at']}｜{m['title']}：{m['summary']}（来源：{m['source']}）" for m in memories]))
            else:
                reply="在社团长期记忆里没找到和这段描述相关的记录。可以换个关键词或日期再问，也可以直接告诉我新情况，我来记下来。"
            result={"intent":intent,"memories_used":memories}
        elif intent=="knowledge":
            krows = find_relevant_knowledge(conn, data.club_id, data.message)
            llm_reply = None
            if krows:
                try:
                    ktxt = "\n".join(["- 条目:{}（{}）\n  内容:{}\n  来源:{}".format(
                        k["title"], k["category"], k["content"], k["source"]) for k in krows[:4]])
                    llm_reply = await call_llm([
                        {"role": "system", "content": "你是高校音乐剧社团的知识库助手。基于下方专业知识条目回答用户问题。要求：①答案分点、结构清晰；②结尾注明引用条目名与来源；③条目不足以回答的部分明确说明，不得编造；④结合本会话历史理解追问（「那第二点呢」「刚才说的」）。" + ctx_tail},
                        *hist_msgs,
                        {"role": "user", "content": "问题：" + data.message + "\n\n知识条目：\n" + ktxt}])
                except Exception:
                    llm_reply = None
            if llm_reply:
                reply = llm_reply
            elif krows:
                reply = "在专业知识库里找到这些相关条目：\n" + "\n".join(
                    [f"· 《{k['title']}》（{k['category']}）：{k['content'][:100]}……（来源：{k['source']}）" for k in krows])
            else:
                reply = "专业知识库里暂时没有匹配的条目。目前收录了唱法训练、舞美技术、社团 SOP 等，可以换个问法，比如『怎么练说唱』『报销流程』『三点布光』。"
            result = {"intent": intent, "knowledge_used": krows}
        elif intent=="member_lookup":
            filter_words = ("能", "会", "找", "推荐", "筛", "顶上", "段位", "擅长", "适合", "谁可以", "哪些人", "安排谁", "挑")
            if any(w in data.message for w in filter_words):
                from agents import MemberAgent
                ma = MemberAgent(conn, data.club_id, conversation_id, "inline-" + uuid.uuid4().hex[:8])
                ma_out = await ma.run({"brief": data.message}, memories)
                picks = ma_out.get("picks", [])
                if picks:
                    reply = "按你的要求把成员档案筛了一遍，这几位顶得上：\n" + "\n".join(
                        f"· {p['name']}（{p.get('match', '')}）——{p.get('reason', '')}" for p in picks)
                    if ma_out.get("note"):
                        reply += f"\n\n补充：{ma_out['note']}"
                else:
                    reply = "把档案筛了一遍，暂时没有技能完全对得上的人。可以放宽一点条件，或者先排个培训。"
                result={"intent":intent,"members":picks,"memories_used":memories,"member_agent":True}
            else:
                rows=conn.execute("SELECT name,department,role,interests_json,skills_json FROM members WHERE club_id=?",(data.club_id,)).fetchall()
                members=[{"name":r["name"],"department":r["department"],"role":r["role"],"interests":json.loads(r["interests_json"]),"skills":json.loads(r["skills_json"])} for r in rows]
                reply=f"当前成员档案中有 {len(members)} 位成员。兴趣和技能只展示成员主动提供且授权用于社团管理的信息。" if members else "目前还没有录入成员档案。请先在成员管理中录入成员自愿提供的兴趣与技能信息。"
                result={"intent":intent,"members":members,"memories_used":memories}
        else:
            memory_context = "\n".join(
                [f"- {m['occurred_at']}｜{m['category']}｜{m['title']}：{m['summary']}" for m in memories]
            ) or "暂无匹配的社团历史记忆。"
            llm_messages=[
                {"role":"system","content":
                    "你是高校社团管理助手 ClubMind。用中文回答，明确区分已知事实、建议和待确认事项。"
                    "不得虚构学校规定、成员信息或已经执行的操作。未经用户明确确认，不得声称已创建活动、"
                    "发布通知、采购或提交审批。若涉及隐私，仅使用已授权的成员信息。"
                    "你有本会话的完整历史，必须结合历史理解追问、指代和「改成…」「还是那个」这类修正，"
                    "不要每轮都从零开始回答。\n\n社团记忆（只能作为有来源的上下文，不相关请忽略）：\n"
                    + memory_context + ctx_tail},
                *hist_msgs,
                {"role":"user","content":data.message}
            ]
            llm_reply=await call_llm(llm_messages)
            reply=llm_reply or "我已收到你的需求。当前后端已连接数据库、时间轴检索和基础 Agent 路由。你可以尝试：策划活动、查询成员兴趣，或回顾上次活动。若需要开放式智能问答，请在 backend/.env 配置兼容模型的 API Key。"
            result={"intent":intent,"memories_used":memories,"llm_used":bool(llm_reply)}
        conn.execute("INSERT INTO messages(conversation_id,role,content,channel,created_at) VALUES(?,?,?,?,?)",
                     (conversation_id,"assistant",reply,channel,now_iso()))
        conn.execute("UPDATE conversations SET updated_at=? WHERE id=?",(now_iso(),conversation_id))
        return {"conversation_id":conversation_id,"reply":reply,**result,"memory":memory_report}


@app.get("/api/conversations")
def list_conversations(club_id: int = 1, limit: int = 20):
    """三端共用的会话列表：网页端可据此恢复/切换历史对话"""
    with db() as conn:
        rows = conn.execute(
            "SELECT id,title,channel,created_at,updated_at FROM conversations "
            "WHERE club_id=? ORDER BY updated_at DESC LIMIT ?", (club_id, min(limit, 50))).fetchall()
        result = []
        for r in rows:
            count = conn.execute("SELECT COUNT(*) n FROM messages WHERE conversation_id=?", (r["id"],)).fetchone()["n"]
            last = conn.execute("SELECT content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 1",
                                (r["id"],)).fetchone()
            result.append({**dict(r), "message_count": count,
                           "preview": re.sub(r"\s+", " ", last["content"])[:80] if last else ""})
        return result


@app.get("/api/conversations/{conversation_id}")
def get_conversation_detail(conversation_id: str):
    with db() as conn:
        conv = conn.execute("SELECT * FROM conversations WHERE id=?", (conversation_id,)).fetchone()
        if not conv:
            raise HTTPException(404, "会话不存在")
        rows = conn.execute(
            "SELECT role,content,channel,created_at FROM messages WHERE conversation_id=? ORDER BY id",
            (conversation_id,)).fetchall()
        return {"conversation": dict(conv), "messages": [dict(r) for r in rows]}


@app.get("/api/conversations/{conversation_id}/messages")
def get_conversation_messages(conversation_id: str):
    with db() as conn:
        rows=conn.execute("SELECT role,content,channel,created_at FROM messages WHERE conversation_id=? ORDER BY id",(conversation_id,)).fetchall()
        return [dict(r) for r in rows]


@app.get("/api/runs/{run_id}")
def get_run_trace(run_id: str):
    with db() as conn:
        trace = get_run_detail(conn, run_id)
        if not trace:
            raise HTTPException(404, "编排记录不存在")
        return {"run_id": run_id, "steps": trace}


class TtsRequest(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    voice: str = "Dylan"


@app.post("/api/daily/summary")
async def daily_summary(club_id: int = 1, force: bool = False):
    with db() as conn:
        return await generate_daily_summary(conn, club_id, force=force)


@app.post("/api/tts")
async def tts_endpoint(data: TtsRequest):
    try:
        path = await synthesize_speech(data.text, data.voice)
    except Exception as exc:
        raise HTTPException(502, f"语音合成失败：{type(exc).__name__}: {exc}")
    return FileResponse(path, media_type="audio/wav", filename=os.path.basename(path))
