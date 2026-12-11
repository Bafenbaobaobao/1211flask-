# -*- coding: utf-8 -*-
"""Daily Planning Agent：每日总结 + 到期提醒（规则打底 LLM 润色，落库留痕）"""
import json
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any

import asyncio

from agents import call_llm, now_iso


def _fmt_task(r) -> str:
    return f"{r['title']}（{r['owner'] or '未分配'}，截止 {r['due_date'] or '未定'}）"


async def generate_daily_summary(conn: sqlite3.Connection, club_id: int, force: bool = False) -> dict[str, Any]:
    today = date.today()
    tomorrow = today + timedelta(days=1)
    today_str = today.isoformat()

    if not force:
        existing = conn.execute(
            "SELECT subtitle FROM records WHERE club_id=? AND section='daily_summary' AND record_date=? "
            "ORDER BY id DESC LIMIT 1", (club_id, today_str)).fetchone()
        if existing and existing["subtitle"]:
            return {"date": today_str, "summary": existing["subtitle"], "llm_used": None,
                    "cached": True, "data": {}}

    due_tasks = conn.execute(
        "SELECT * FROM tasks WHERE club_id=? AND status NOT IN ('已完成','已取消') "
        "AND due_date IS NOT NULL AND due_date<=? ORDER BY due_date LIMIT 10",
        (club_id, tomorrow_str := tomorrow.isoformat())).fetchall()
    upcoming = conn.execute(
        "SELECT * FROM events WHERE club_id=? AND event_date>=? AND status!='已完成' "
        "ORDER BY event_date LIMIT 5", (club_id, today_str)).fetchall()
    new_memories = conn.execute(
        "SELECT title,category,summary FROM memories WHERE club_id=? AND occurred_at LIKE ? "
        "ORDER BY occurred_at DESC LIMIT 10", (club_id, today_str + "%")).fetchall()
    pending = conn.execute(
        "SELECT COUNT(*) c FROM pending_actions WHERE club_id=? AND status='pending'",
        (club_id,)).fetchone()["c"]

    data = {
        "today": today_str,
        "due_soon": [_fmt_task(r) for r in due_tasks],
        "upcoming_events": [f"{r['title']}（{r['event_date']}，{r['status']}，预算{r['budget']:.0f}）"
                            for r in upcoming],
        "new_records_today": [f"[{r['category']}] {r['title']}" for r in new_memories],
        "pending_confirmations": pending,
        "risks": (["有事项临近截止未完成"] if due_tasks else []) +
                 (["有待确认的操作未处理"] if pending else []),
    }

    rule_text_parts = [f"社长早上好，今天是 {today_str}。"]
    rule_text_parts.append("今日要务：" + "；".join(data["due_soon"]) if data["due_soon"]
                          else "今日要务：没有临期任务，节奏可以自己掌握。")
    if data["upcoming_events"]:
        rule_text_parts.append("近期活动：" + "；".join(data["upcoming_events"]))
    if data["new_records_today"]:
        rule_text_parts.append("昨日至今新增记录 " + str(len(data["new_records_today"])) + " 条。")
    if data["risks"]:
        rule_text_parts.append("风险提示：" + "、".join(data["risks"]) + "。")
    rule_text = "\n".join(rule_text_parts)

    summary_text = rule_text
    llm_used = False
    try:
        reply = await call_llm([
            {"role": "system",
             "content": "你是音乐剧社的 Daily Planning Agent，为社长写每日晨报。基于结构化数据输出 200 字内的晨报："
                        "今日要务、近期活动、新增动态、风险提示。语气干练利索带一点活人感，先结论后细节，"
                        "不堆感叹号，不写客服腔。没有内容的板块直接跳过，不许编造数据。"},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False)}])
        if reply and len(reply.strip()) > 30:
            summary_text = reply.strip()
            llm_used = True
    except Exception:
        pass

    title = f"每日总结 {today_str}"
    conn.execute(
        "INSERT INTO records(club_id,section,title,subtitle,status,record_date,owner,tag,source,created_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?)",
        (club_id, "daily_summary", title, summary_text, "已生成", today_str,
         "Daily Planning Agent", "每日晨报", "自动生成", now_iso()))
    conn.execute(
        "INSERT INTO memories(club_id,occurred_at,category,title,summary,source,tags_json,related_type,related_id)"
        " VALUES(?,?,?,?,?,?,?,NULL,NULL)",
        (club_id, now_iso(), "每日总结", title, summary_text[:300],
         "Daily Planning Agent", json.dumps(["每日总结", "主动规划"], ensure_ascii=False)))

    return {"date": today_str, "summary": summary_text, "llm_used": llm_used, "data": data}


async def _scheduler_loop(club_id: int = 1, check_seconds: int = 300):
    """每天 08:00 后的第一个检查点生成晨报；以 records 里的当日记录做幂等"""
    from main import db  # 延迟导入避免循环
    while True:
        try:
            now = datetime.now()
            if now.hour >= 8:
                with db() as conn:
                    exists = conn.execute(
                        "SELECT id FROM records WHERE club_id=? AND section='daily_summary' "
                        "AND record_date=?", (club_id, now.date().isoformat())).fetchone()
                    if not exists:
                        await generate_daily_summary(conn, club_id)
                        print("[scheduler] daily summary generated", flush=True)
        except Exception as exc:
            print("[scheduler] error:", type(exc).__name__, exc, flush=True)
        await asyncio.sleep(check_seconds)


def start_scheduler(club_id: int = 1):
    asyncio.get_event_loop().create_task(_scheduler_loop(club_id))
