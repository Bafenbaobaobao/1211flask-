"""Core assistant logic shared by Flask API routes."""
import json
import re
from datetime import datetime, timedelta
from typing import Any

from agents import get_run_detail, orchestrate_plan


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def add_memory(conn, club_id: int, category: str, title: str, summary: str,
               source: str, tags: list[str], related_type: str = "", related_id: int | None = None):
    conn.execute(
        """INSERT INTO memories(
            club_id,occurred_at,category,title,summary,source,tags_json,related_type,related_id
        ) VALUES(?,?,?,?,?,?,?,?,?)""",
        (club_id, now_iso(), category, title, summary, source,
         json.dumps(tags, ensure_ascii=False), related_type, related_id),
    )


def create_event_bundle(conn, club_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    event_date = payload.get("event_date") or (
        datetime.now().date() + timedelta(days=14)
    ).isoformat()
    cursor = conn.execute(
        """INSERT INTO events(
            club_id,title,description,event_date,venue,status,budget,created_at
        ) VALUES(?,?,?,?,?,?,?,?)""",
        (club_id, payload["title"], payload.get("description", ""), event_date,
         payload.get("venue", ""), "策划中", float(payload.get("budget", 0)), now_iso()),
    )
    event_id = cursor.lastrowid

    related = [
        ("finance", f"{payload['title']}｜预算与采购核对",
         "由活动创建自动生成，请补充预算并提交审批", "待审批", "财务负责人", "活动预算"),
        ("collaboration", f"{payload['title']}｜活动预告与宣传",
         "由活动创建自动生成，请确认宣传渠道与发布时间", "草稿", "宣传部", "活动宣传"),
    ]
    for section, title, subtitle, status, owner, tag in related:
        conn.execute(
            """INSERT INTO records(
                club_id,section,title,subtitle,status,record_date,owner,tag,source,created_at
            ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (club_id, section, title, subtitle, status, event_date, owner, tag,
             payload["title"], now_iso()),
        )

    for title, owner in [
        (f"核对「{payload['title']}」预算与采购需求", "财务负责人"),
        (f"准备「{payload['title']}」活动宣传内容", "宣传部"),
    ]:
        conn.execute(
            """INSERT INTO tasks(
                club_id,title,owner,due_date,status,source,related_event_id,created_at
            ) VALUES(?,?,?,?,?,?,?,?)""",
            (club_id, title, owner, event_date, "待处理", "活动管理自动关联",
             event_id, now_iso()),
        )

    add_memory(
        conn, club_id, "活动决策", f"创建活动：{payload['title']}",
        "活动已创建，并自动关联预算采购、宣传准备与待办任务。补充说明：" +
        (payload.get("description") or "暂无"),
        "活动管理 Agent", ["活动", "跨模块联动", "待执行"], "event", event_id,
    )
    return {
        "event_id": event_id,
        "title": payload["title"],
        "event_date": event_date,
        "generated_records": 2,
        "generated_tasks": 2,
        "memory_created": True,
    }


def load_history(conn, conversation_id: str, limit: int = 12) -> list[dict[str, str]]:
    rows = conn.execute(
        "SELECT role,content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
        (conversation_id, limit),
    ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]


def cross_channel_context(conn, club_id: int, exclude_conversation: str,
                          max_convs: int = 3, turns: int = 4) -> str:
    conversations = conn.execute(
        "SELECT id,title,channel,updated_at FROM conversations "
        "WHERE club_id=? AND id<>? ORDER BY updated_at DESC LIMIT ?",
        (club_id, exclude_conversation, max_convs),
    ).fetchall()
    lines = []
    for conversation in conversations:
        rows = conn.execute(
            "SELECT role,content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
            (conversation["id"], turns),
        ).fetchall()
        if not rows:
            continue
        brief = " / ".join(
            ("用户" if row["role"] == "user" else "ClubMind") + "：" +
            re.sub(r"\\s+", " ", row["content"])[:150]
            for row in reversed(rows)
        )
        channel = conversation["channel"] or "web"
        channel_label = {"web": "网页端", "miniprogram": "小程序", "qq": "QQ 群"}.get(channel, channel)
        lines.append(f"- [{str(conversation['updated_at'])[:10]} · {channel_label}] {brief}")
    if not lines:
        return ""
    return (
        "近期其他会话/端口的对话记录（用于理解跨端上下文，引用时说明是历史对话，"
        "不要当作已确认的新事实）：\\n" + "\\n".join(lines)
    )


def history_messages(history: list[dict[str, str]], limit: int = 10) -> list[dict[str, str]]:
    return [{"role": item["role"], "content": item["content"][:1200]} for item in history[-limit:]]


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


def find_relevant_memories(conn, club_id: int, query: str, limit: int = 8):
    segments = re.findall(r"[一-鿿]{2,}|[A-Za-z0-9]{3,}", query)
    grams = set()
    for segment in segments:
        if re.match(r"[A-Za-z0-9]", segment):
            grams.add(segment.lower())
        else:
            grams.add(segment)
            grams.update(segment[i:i + 2] for i in range(len(segment) - 1))
    stop = {"我们", "什么", "怎么样", "如何", "还有", "哪些", "讨论了", "一下", "看看", "请问", "是不是", "有没有"}
    grams = {gram for gram in grams if gram not in stop and len(gram.strip()) >= 2}
    rows = conn.execute(
        "SELECT * FROM memories WHERE club_id=? ORDER BY occurred_at DESC LIMIT 200",
        (club_id,),
    ).fetchall()
    scored = []
    for row in rows:
        text = (row["title"] + " " + row["summary"] + " " + row["category"] + " " +
                row["tags_json"] + " " + row["source"]).lower()
        score = sum(1 for gram in grams if gram in text)
        if score:
            scored.append((score, row))
    scored.sort(key=lambda item: (item[0], item[1]["occurred_at"]), reverse=True)
    return [{
        "id": row["id"], "occurred_at": row["occurred_at"], "category": row["category"],
        "title": row["title"], "summary": row["summary"], "source": row["source"],
        "tags": json.loads(row["tags_json"]),
    } for _, row in scored[:limit]]


def find_relevant_knowledge(conn, club_id: int, query: str, limit: int = 4):
    segments = re.findall(r"[一-鿿]{2,}|[A-Za-z0-9]{3,}", query)
    grams = set()
    for segment in segments:
        if re.match(r"[A-Za-z0-9]", segment):
            grams.add(segment.lower())
        else:
            grams.add(segment)
            grams.update(segment[i:i + 2] for i in range(len(segment) - 1))
    stop = {"什么", "怎么", "如何", "请问", "一下", "哪些", "了解", "介绍", "告诉", "想要", "帮我"}
    grams = {gram for gram in grams if gram not in stop and len(gram.strip()) >= 2}
    rows = conn.execute("SELECT * FROM knowledge WHERE club_id=? ORDER BY id", (club_id,)).fetchall()
    scored = []
    for row in rows:
        text = (row["title"] + " " + row["content"] + " " + row["category"] + " " + row["tags_json"]).lower()
        score = sum(1 for gram in grams if gram in text)
        if score:
            scored.append((score, row))
    scored.sort(key=lambda item: -item[0])
    return [{
        "id": row["id"], "title": row["title"], "category": row["category"],
        "content": row["content"], "tags": json.loads(row["tags_json"]),
        "source": row["source"],
    } for _, row in scored[:limit]]
