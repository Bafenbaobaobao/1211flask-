# -*- coding: utf-8 -*-
"""ClubMind 多 Agent 协作层：主控编排 + 专业 Agent（独立上下文 / 执行留痕 / LLM 失败规则兜底）"""
import json
import os
import re
import sqlite3
import time
import uuid
from datetime import datetime, timedelta
from typing import Any

from dotenv import load_dotenv
from llm_client import post_chat_completion

load_dotenv()

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))

MEMBER_NOTE = "成员兴趣与技能仅包含本人主动提供且授权用于社团管理的信息。"


async def call_llm(messages: list[dict[str, str]]) -> str | None:
    if not LLM_API_KEY or not LLM_BASE_URL:
        return None
    url = LLM_BASE_URL.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {LLM_API_KEY}", "Content-Type": "application/json"}
    body = {"model": LLM_MODEL, "messages": messages, "temperature": 0.35}
    data = await post_chat_completion(url, headers, body, LLM_TIMEOUT)
    return data["choices"][0]["message"]["content"]


def parse_json_loose(text: str | None) -> dict[str, Any] | None:
    """从 LLM 回复中抠 JSON（容忍 ```json 包裹和前后废话）"""
    if not text:
        return None
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _clamp_weekend(date_str: str) -> str:
    """把活动日期钳到未来 7-21 天内的周六，防止 LLM 乱给日期"""
    today = datetime.now().date()
    try:
        d = datetime.strptime((date_str or "")[:10], "%Y-%m-%d").date()
    except Exception:
        d = today + timedelta(days=12)
    lo, hi = today + timedelta(days=7), today + timedelta(days=21)
    if not (lo <= d <= hi and d.weekday() == 5):
        d = lo + timedelta(days=(5 - lo.weekday()) % 7)
    return d.isoformat()


def ensure_agent_tables(conn: sqlite3.Connection) -> None:
    conn.execute("""CREATE TABLE IF NOT EXISTS agent_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL, club_id INTEGER NOT NULL, conversation_id TEXT NOT NULL,
        agent_name TEXT NOT NULL, status TEXT NOT NULL,
        input_json TEXT, output_json TEXT, error TEXT,
        duration_ms INTEGER, created_at TEXT NOT NULL)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_runs_run ON agent_runs(run_id)")


def _remember_block(memories: list[dict]) -> str:
    if not memories:
        return "社团长期记忆：暂无相关历史记录。"
    lines = [f"- {m['occurred_at']}｜{m['category']}｜{m['title']}：{m['summary']}（来源：{m['source']}）"
             for m in memories[:6]]
    return "社团长期记忆（引用时保留来源与时间）：\n" + "\n".join(lines)


class BaseAgent:
    """专业 Agent 基类：独立上下文 + 执行留痕"""
    name = "base"
    display = "基础 Agent"
    system_prompt = ""

    def __init__(self, conn: sqlite3.Connection, club_id: int, conversation_id: str, run_id: str):
        self.conn = conn
        self.club_id = club_id
        self.conversation_id = conversation_id
        self.run_id = run_id
        self.context: list[dict[str, str]] = [{"role": "system", "content": self.system_prompt}]

    def _trace_start(self, task: str) -> int:
        cur = self.conn.execute(
            "INSERT INTO agent_runs(run_id,club_id,conversation_id,agent_name,status,input_json,created_at)"
            " VALUES(?,?,?,?,?,?,?)",
            (self.run_id, self.club_id, self.conversation_id, self.display, "running",
             json.dumps({"task": task}, ensure_ascii=False), now_iso()))
        return cur.lastrowid

    def _trace_end(self, row_id: int, output: dict, status: str = "ok", error: str = "", ms: int = 0):
        self.conn.execute(
            "UPDATE agent_runs SET status=?, output_json=?, error=?, duration_ms=? WHERE id=?",
            (status, json.dumps(output, ensure_ascii=False), error, ms, row_id))

    async def ask(self, task: str) -> str | None:
        """带独立上下文的 LLM 调用；失败抛异常由调用方兜底"""
        self.context.append({"role": "user", "content": task})
        reply = await call_llm(self.context)
        if reply:
            self.context.append({"role": "assistant", "content": reply})
        return reply

    async def run(self, task: dict[str, Any], memories: list[dict]) -> dict[str, Any]:
        row_id = self._trace_start(task.get("brief", ""))
        t0 = time.perf_counter()
        try:
            output = await self.execute(task, memories)
            ms = int((time.perf_counter() - t0) * 1000)
            self._trace_end(row_id, output, "ok", ms=ms)
            output["duration_ms"] = ms
            return output
        except Exception as exc:  # LLM 或解析失败 → 规则兜底
            output = self.fallback(task, memories)
            ms = int((time.perf_counter() - t0) * 1000)
            self._trace_end(row_id, output, "fallback", f"{type(exc).__name__}: {exc}"[:300], ms)
            output["duration_ms"] = ms
            output["fallback"] = True
            return output

    async def execute(self, task: dict[str, Any], memories: list[dict]) -> dict[str, Any]:
        raise NotImplementedError

    def fallback(self, task: dict[str, Any], memories: list[dict]) -> dict[str, Any]:
        raise NotImplementedError


class MemberAgent(BaseAgent):
    """成员管理 Agent：真筛选——按技能/经历/到场性挑「顶得上」的人"""
    name = "member"
    display = "成员管理 Agent"
    system_prompt = (
        "你是音乐剧社的成员管理Agent。任务：根据活动需求，从成员档案里筛出真正顶得上的人，"
        "而不是泛泛的『感兴趣的人』。筛选维度：①技能是否对得上（说唱/声乐/舞蹈/表演/灯光音效/宣传/后勤等）"
        "②过往参与经历 ③可到场性与档期备注。宁可少荐不凑数。" + MEMBER_NOTE +
        "\n只输出 JSON：{\"picks\":[{\"name\":\"\",\"match\":\"\",\"reason\":\"\"}],\"note\":\"\"}，picks 最多5个，"
        "reason 一句话且具体（提到该成员的技能或经历）。"
    )

    async def execute(self, task: dict, memories: list[dict]) -> dict:
        rows = self.conn.execute(
            "SELECT name,department,role,interests_json,skills_json FROM members WHERE club_id=?",
            (self.club_id,)).fetchall()
        roster = [{"name": r["name"], "department": r["department"], "role": r["role"],
                   "interests": json.loads(r["interests_json"]), "skills": json.loads(r["skills_json"])}
                  for r in rows]
        self.context.append({"role": "system", "content": _remember_block(memories)})
        reply = await self.ask(
            "活动需求：" + task["brief"] + "\n\n成员档案(JSON)：" + json.dumps(roster, ensure_ascii=False))
        data = parse_json_loose(reply)
        if not data or not isinstance(data.get("picks"), list) or not data["picks"]:
            raise ValueError("member agent 无有效 JSON")
        picks = [p for p in data["picks"] if p.get("name")][:5]
        return {"picks": picks, "note": data.get("note", ""), "roster_size": len(roster)}

    def fallback(self, task: dict, memories: list[dict]) -> dict:
        rows = self.conn.execute(
            "SELECT name,department,role,interests_json,skills_json FROM members WHERE club_id=?",
            (self.club_id,)).fetchall()
        kw = ["说唱", "rap", "声乐", "舞蹈", "表演", "主演", "宣传", "推文", "后勤", "音效", "灯光"]
        picks = []
        for r in rows:
            skills = json.loads(r["skills_json"])
            interests = json.loads(r["interests_json"])
            hit = [s for s in skills + interests for k in kw if k in s.lower() or k in s]
            if hit:
                picks.append({"name": r["name"], "match": "、".join(sorted(set(hit))[:3]),
                              "reason": "技能标签匹配（规则兜底）"})
            if len(picks) >= 5:
                break
        return {"picks": picks, "note": "LLM 不可用，规则标签匹配", "roster_size": len(rows)}


class FinanceAgent(BaseAgent):
    """财务 Agent：预算清单，总额卡上限"""
    name = "finance"
    display = "财务 Agent"
    system_prompt = (
        "你是音乐剧社的财务管理Agent。根据活动需求与预算上限，给出采购/费用清单："
        "必须含场地物料、道具装饰、茶歇机动等常见科目，总额不得超过上限，每项一句理由。"
        "历史预算数据供参考，避免重复超支。\n"
        "只输出 JSON：{\"items\":[{\"item\":\"\",\"amount\":0,\"note\":\"\"}],\"total\":0,\"note\":\"\"}"
    )

    async def execute(self, task: dict, memories: list[dict]) -> dict:
        self.context.append({"role": "system", "content": _remember_block(memories)})
        reply = await self.ask(
            f"活动需求：{task['brief']}\n预算上限：{task.get('budget', 500)} 元\n"
            "请给出清单。日期用 YYYY-MM-DD。")
        data = parse_json_loose(reply)
        if not data or not isinstance(data.get("items"), list) or not data["items"]:
            raise ValueError("finance agent 无有效 JSON")
        total = sum(float(i.get("amount", 0)) for i in data["items"])
        cap = float(task.get("budget", 500))
        if total > cap:
            data["note"] = (data.get("note") or "") + f"（总额{total:.0f}超上限，已由主控标注风险）"
            data["over_budget"] = True
        data["total"] = total
        return data

    def fallback(self, task: dict, memories: list[dict]) -> dict:
        cap = float(task.get("budget", 500))
        items = [{"item": "场地布置与物料", "amount": cap * 0.3, "note": "背景板/桌椅/指示"},
                 {"item": "道具与装饰", "amount": cap * 0.25, "note": "主题道具采购"},
                 {"item": "茶歇饮水", "amount": cap * 0.25, "note": "参与者补给"},
                 {"item": "机动备用", "amount": cap * 0.2, "note": "应对临时开支"}]
        return {"items": items, "total": cap, "note": "LLM 不可用，标准比例模板"}


class ContentAgent(BaseAgent):
    """宣传内容 Agent：推文草稿 + 群通知（口播友好）"""
    name = "content"
    display = "宣传内容 Agent"
    system_prompt = (
        "你是音乐剧社的宣传内容Agent。为活动产出两条文案："
        "①activity_post：公众号/推文风格，120字内，活泼带梗但不过量emoji；"
        "②group_notice：群通知，60字内，口播友好，无括号无符号堆砌（会转成语音播出）。"
        "文案里的事实（时间地点预算）若未知就留待确认，不许编造。\n"
        "只输出 JSON：{\"activity_post\":\"\",\"group_notice\":\"\"}"
    )

    async def execute(self, task: dict, memories: list[dict]) -> dict:
        self.context.append({"role": "system", "content": _remember_block(memories)})
        reply = await self.ask("活动需求：" + task["brief"] + "\n已定信息：" +
                               json.dumps(task.get("known", {}), ensure_ascii=False))
        data = parse_json_loose(reply)
        if not data or not data.get("activity_post") or not data.get("group_notice"):
            raise ValueError("content agent 无有效 JSON")
        return {"activity_post": data["activity_post"], "group_notice": data["group_notice"]}

    def fallback(self, task: dict, memories: list[dict]) -> dict:
        title = task.get("known", {}).get("title") or "社团主题活动"
        return {"activity_post": f"【活动预告】{title} 来啦！时间地点待定，敬请期待后续推送～",
                "group_notice": f"各位社员，{title}开始筹备了，时间地点确认后第一时间通知，想帮忙的找我报名。",
                "note": "LLM 不可用，模板文案"}


class EventAgent(BaseAgent):
    """活动策划 Agent：汇总各方成果出完整方案"""
    name = "event"
    display = "活动策划 Agent"
    system_prompt = (
        "你是音乐剧社的活动策划Agent（主策划）。基于活动需求和成员/财务/宣传 Agent 的成果，"
        "产出一份可执行方案：主题、日期（两周内选一个周末）、场地建议、流程（4-6个环节含时间点）、"
        "亮点2-3条、风险1-2条。日期必须落在未来两周内的周末，格式 YYYY-MM-DD。\n"
        "只输出 JSON：{\"title\":\"\",\"theme\":\"\",\"event_date\":\"\",\"venue\":\"\","
        "\"flow\":[{\"time\":\"\",\"item\":\"\"}],\"highlights\":[\"\"],\"risks\":[\"\"]}"
    )

    async def execute(self, task: dict, memories: list[dict]) -> dict:
        self.context.append({"role": "system", "content": _remember_block(memories)})
        reply = await self.ask(
            "活动需求：" + task["brief"] +
            f"\n\n今天是 {task.get('today')}；活动日期必须选从今天算 7-21 天内的周六或周日。"
            "\n\n成员筛选结果：" +
            json.dumps(task.get("member_out", {}), ensure_ascii=False)[:1200] +
            "\n\n预算清单：" + json.dumps(task.get("finance_out", {}), ensure_ascii=False)[:800])
        data = parse_json_loose(reply)
        if not data or not data.get("title") or not data.get("event_date"):
            raise ValueError("event agent 无有效 JSON")
        data["event_date"] = _clamp_weekend(str(data.get("event_date", "")))
        return data

    def fallback(self, task: dict, memories: list[dict]) -> dict:
        m = re.search(r"《([^》]+)》", task["brief"])
        title = f"《{m.group(1)}》主题交流会" if m else "音乐剧主题交流会"
        return {"title": title, "theme": "主题交流", "event_date": (datetime.now().date() + timedelta(days=12)).isoformat(),
                "venue": "待定（建议校内活动室）",
                "flow": [{"time": "19:00", "item": "开场与破冰"}, {"time": "19:20", "item": "主题分享"},
                         {"time": "20:00", "item": "片段演绎"}, {"time": "20:40", "item": "自由交流"}],
                "highlights": ["主题演绎环节", "社员才艺展示"], "risks": ["场地需提前预约"],
                "note": "LLM 不可用，规则方案"}


async def orchestrate_plan(conn: sqlite3.Connection, club_id: int, conversation_id: str,
                           brief: str, memories: list[dict],
                           history: list[dict] | None = None,
                           cross_context: str = "") -> dict[str, Any]:
    """主控 Agent：拆解 → 依次调度专业 Agent → 汇总方案 → 生成待确认操作。
    history / cross_context 由后端注入，让「改成预算300」「还是上次那个活动」这类
    追问能接上本会话和其他端口的对话，而不是每轮从零开始。"""
    run_id = str(uuid.uuid4())
    ensure_agent_tables(conn)

    budget_m = re.search(r"(\d{2,6})\s*(?:元|块|rmb|RMB)", brief)
    budget = int(budget_m.group(1)) if budget_m else 500

    context_parts: list[str] = []
    if history:
        lines = [("用户" if h.get("role") == "user" else "ClubMind") + "：" +
                 re.sub(r"\s+", " ", str(h.get("content", "")))[:300]
                 for h in history[-6:]]
        context_parts.append("【本会话此前对话（用于理解「改成」「还是那个」等指代）】\n" + "\n".join(lines))
    if cross_context:
        context_parts.append(cross_context)
    enriched_brief = brief + ("\n\n" + "\n\n".join(context_parts) if context_parts else "")

    member = MemberAgent(conn, club_id, conversation_id, run_id)
    finance = FinanceAgent(conn, club_id, conversation_id, run_id)
    content = ContentAgent(conn, club_id, conversation_id, run_id)
    event = EventAgent(conn, club_id, conversation_id, run_id)

    pipeline: list[dict[str, Any]] = []

    t0 = time.perf_counter()
    member_out = await member.run({"brief": enriched_brief, "budget": budget}, memories)
    pipeline.append(_pipe(member.display, member_out))
    finance_out = await finance.run({"brief": enriched_brief, "budget": budget}, memories)
    pipeline.append(_pipe(finance.display, finance_out))
    event_out = await event.run({"brief": enriched_brief, "budget": budget, "today": now_iso(),
                                 "member_out": member_out, "finance_out": finance_out}, memories)
    pipeline.append(_pipe(event.display, event_out))
    content_out = await content.run({"brief": enriched_brief,
                                     "known": {"title": event_out.get("title", ""),
                                               "event_date": event_out.get("event_date", "")}},
                                    memories)
    pipeline.append(_pipe(content.display, content_out))
    total_ms = int((time.perf_counter() - t0) * 1000)

    # 落待确认操作（确认流保持与旧版兼容）
    payload = {"title": event_out.get("title", "社团主题活动"),
               "description": brief,
               "event_date": event_out.get("event_date"),
               "venue": event_out.get("venue", ""),
               "budget": float(finance_out.get("total", budget)),
               "plan": {k: event_out.get(k) for k in ("theme", "flow", "highlights", "risks")},
               "member_picks": member_out.get("picks", []),
               "finance_items": finance_out.get("items", []),
               "copy": {k: content_out.get(k) for k in ("activity_post", "group_notice")}}
    action_id = str(uuid.uuid4())
    conn.execute("INSERT INTO pending_actions(id,club_id,conversation_id,action_type,payload_json,status,created_at)"
                 " VALUES(?,?,?,?,?,?,?)",
                 (action_id, club_id, conversation_id, "create_event",
                  json.dumps(payload, ensure_ascii=False), "pending", now_iso()))

    picks_line = "、".join(p["name"] for p in payload["member_picks"][:4]) or "待补充"
    memory_hint = (f"，已结合本会话 {len(history or []) // 2} 轮历史对话"
                   + ("及其他端口近期对话" if cross_context else "")) if (history or cross_context) else ""
    reply = (
        f"各Agent已接力完成（用时{total_ms}ms）{memory_hint}：\n"
        f"· 成员管理：推荐 {picks_line}\n"
        f"· 财务：预算合计 {payload['budget']:.0f} 元 / 上限 {budget} 元"
        + ("（超支已标注）" if finance_out.get("over_budget") else "") + "\n"
        f"· 活动：{payload['title']}，{payload['event_date']}，{payload['venue'] or '场地待定'}\n"
        f"· 宣传：推文与群通知草稿已备好\n\n"
        "是否确认创建？回复「确认创建」落库，或继续说要改哪里。"
    )
    return {"run_id": run_id, "reply": reply, "pipeline": pipeline,
            "pending_action_id": action_id, "payload": payload, "total_ms": total_ms}


def _pipe(agent: str, out: dict) -> dict:
    return {"agent": agent, "status": "fallback" if out.get("fallback") else "ok",
            "duration_ms": out.get("duration_ms", 0), "output": out}


def get_run_detail(conn: sqlite3.Connection, run_id: str) -> list[dict]:
    rows = conn.execute("SELECT agent_name,status,input_json,output_json,error,duration_ms,created_at"
                        " FROM agent_runs WHERE run_id=? ORDER BY id", (run_id,)).fetchall()
    return [{"agent": r["agent_name"], "status": r["status"],
             "input": json.loads(r["input_json"] or "{}"),
             "output": json.loads(r["output_json"] or "{}"),
             "error": r["error"], "duration_ms": r["duration_ms"], "created_at": r["created_at"]}
            for r in rows]
