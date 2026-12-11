"""AI assistant chat endpoint migrated from FastAPI to Flask."""
import json
import re
import uuid

from flask import Blueprint, abort, current_app, jsonify, request

from agents import MemberAgent, call_llm, orchestrate_plan
from ..database import transaction
from ..services.assistant_service import (
    add_memory,
    classify_request,
    create_event_bundle,
    cross_channel_context,
    find_relevant_knowledge,
    find_relevant_memories,
    history_messages,
    load_history,
    now_iso,
)

assistant_bp = Blueprint("assistant", __name__)


@assistant_bp.post("/api/assistant/chat")
async def assistant_chat():
    data = request.get_json(silent=True) or {}
    message = data.get("message")
    if not isinstance(message, str) or not message.strip() or len(message) > 8000:
        return jsonify({"detail": "message 必须为 1-8000 个字符"}), 422

    try:
        club_id = int(data.get("club_id", 1))
    except (TypeError, ValueError):
        return jsonify({"detail": "club_id 必须为整数"}), 422

    channel = str(data.get("channel") or "web").strip()[:32]
    conversation_id = data.get("conversation_id") or str(uuid.uuid4())
    conversation_id = str(conversation_id)

    with transaction() as connection:
        history = load_history(connection, conversation_id)
        cross_context = cross_channel_context(connection, club_id, conversation_id)
        history_for_llm = history_messages(history)
        context_tail = ("\\n\\n" + cross_context) if cross_context else ""
        memory_report = {
            "history_turns": len(history_for_llm) // 2,
            "cross_channel": bool(cross_context),
        }

        existing = connection.execute(
            "SELECT id FROM conversations WHERE id=?",
            (conversation_id,),
        ).fetchone()
        if existing is None:
            connection.execute(
                "INSERT INTO conversations(id,club_id,title,channel,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?)",
                (conversation_id, club_id, message[:60], channel, now_iso(), now_iso()),
            )
        else:
            connection.execute(
                "UPDATE conversations SET channel=? WHERE id=?",
                (channel, conversation_id),
            )

        connection.execute(
            "INSERT INTO messages(conversation_id,role,content,channel,created_at) "
            "VALUES(?,?,?,?,?)",
            (conversation_id, "user", message, channel, now_iso()),
        )

        pending_id = data.get("confirm_action_id")
        if not pending_id and re.search(r"确认创建|确认执行|同意创建|就这么办", message):
            pending_row = connection.execute(
                "SELECT id FROM pending_actions WHERE conversation_id=? AND club_id=? "
                "AND status='pending' ORDER BY created_at DESC LIMIT 1",
                (conversation_id, club_id),
            ).fetchone()
            pending_id = pending_row["id"] if pending_row else None

        if pending_id:
            action = connection.execute(
                "SELECT * FROM pending_actions WHERE id=? AND club_id=? AND status='pending'",
                (pending_id, club_id),
            ).fetchone()
            if action is None:
                abort(404, description="待确认操作不存在或已处理")
            payload = json.loads(action["payload_json"])
            result = create_event_bundle(connection, club_id, payload)
            connection.execute(
                "UPDATE pending_actions SET status='executed' WHERE id=?",
                (pending_id,),
            )
            reply = (
                f"已确认并创建「{result['title']}」。活动、预算核对、宣传草稿、两项待办和时间轴记忆"
                f"均已写入数据库。活动日期：{result['event_date']}。请继续补充场地、参与人数和预算。"
            )
            connection.execute(
                "INSERT INTO messages(conversation_id,role,content,channel,created_at) "
                "VALUES(?,?,?,?,?)",
                (conversation_id, "assistant", reply, channel, now_iso()),
            )
            connection.execute(
                "UPDATE conversations SET updated_at=? WHERE id=?",
                (now_iso(), conversation_id),
            )
            return jsonify({
                "conversation_id": conversation_id,
                "reply": reply,
                "executed": True,
                "workflow": result,
                "memory": memory_report,
            })

        intent = classify_request(message)
        memories = find_relevant_memories(connection, club_id, message)

        if intent == "plan_event":
            orchestration = await orchestrate_plan(
                connection, club_id, conversation_id, message, memories,
                history=history, cross_context=cross_context,
            )
            reply = orchestration["reply"]
            result = {
                "intent": intent,
                "run_id": orchestration["run_id"],
                "pipeline": orchestration["pipeline"],
                "plan": orchestration["payload"],
                "confirmation_required": True,
                "pending_action_id": orchestration["pending_action_id"],
                "memories_used": memories,
            }

        elif intent == "memory_search":
            llm_reply = None
            if memories:
                rows_text = [
                    f"- 时间:{item['occurred_at']}, 类型:{item['category']}, "
                    f"标题:{item['title']}, 内容:{item['summary']}, 来源:{item['source']}"
                    for item in memories[:8]
                ]
                context = "\\n".join(rows_text)
                try:
                    llm_reply = await call_llm([
                        {
                            "role": "system",
                            "content": (
                                "你是高校社团管理助手 ClubMind 的记忆问答模块。基于下方检索到的社团长期记忆回答用户问题。"
                                "硬性要求：①每条事实必须带上发生日期和来源；②只使用记忆里有的信息，记忆里没有的明确说未找到，严禁编造；"
                                "③语气自然简洁，先给答案再给出处。④可以结合本会话历史理解「上次」「刚才」等指代。"
                                + context_tail
                            ),
                        },
                        *history_for_llm,
                        {"role": "user", "content": "问题：" + message + "\\n\\n检索到的记忆：\\n" + context},
                    ])
                except Exception:
                    current_app.logger.exception("LLM memory-search call failed; using retrieval-only response")

            if llm_reply:
                reply = llm_reply
            elif memories:
                reply = "我在社团长期记忆中找到以下相关记录：\\n" + "\\n".join(
                    f"• {item['occurred_at']}｜{item['title']}：{item['summary']}（来源：{item['source']}）"
                    for item in memories
                )
            else:
                reply = "在社团长期记忆里没找到和这段描述相关的记录。可以换个关键词或日期再问，也可以直接告诉我新情况，我来记下来。"
            result = {"intent": intent, "memories_used": memories}

        elif intent == "knowledge":
            knowledge_rows = find_relevant_knowledge(connection, club_id, message)
            llm_reply = None
            if knowledge_rows:
                knowledge_text = "\\n".join(
                    f"- 条目:{item['title']}（{item['category']}）\\n  内容:{item['content']}\\n  来源:{item['source']}"
                    for item in knowledge_rows[:4]
                )
                try:
                    llm_reply = await call_llm([
                        {
                            "role": "system",
                            "content": (
                                "你是高校音乐剧社团的知识库助手。基于下方专业知识条目回答用户问题。要求："
                                "①答案分点、结构清晰；②结尾注明引用条目名与来源；③条目不足以回答的部分明确说明，不得编造；"
                                "④结合本会话历史理解追问（「那第二点呢」「刚才说的」）。" + context_tail
                            ),
                        },
                        *history_for_llm,
                        {"role": "user", "content": "问题：" + message + "\\n\\n知识条目：\\n" + knowledge_text},
                    ])
                except Exception:
                    current_app.logger.exception("LLM knowledge call failed; using retrieval-only response")

            if llm_reply:
                reply = llm_reply
            elif knowledge_rows:
                reply = "在专业知识库里找到这些相关条目：\\n" + "\\n".join(
                    f"· 《{item['title']}》（{item['category']}）：{item['content'][:100]}……（来源：{item['source']}）"
                    for item in knowledge_rows
                )
            else:
                reply = (
                    "专业知识库里暂时没有匹配的条目。目前收录了唱法训练、舞美技术、社团 SOP 等，"
                    "可以换个问法，比如『怎么练说唱』『报销流程』『三点布光』。"
                )
            result = {"intent": intent, "knowledge_used": knowledge_rows}

        elif intent == "member_lookup":
            filter_words = ("能", "会", "找", "推荐", "筛", "顶上", "段位", "擅长", "适合", "谁可以", "哪些人", "安排谁", "挑")
            if any(word in message for word in filter_words):
                member_agent = MemberAgent(
                    connection, club_id, conversation_id, "inline-" + uuid.uuid4().hex[:8]
                )
                member_output = await member_agent.run({"brief": message}, memories)
                picks = member_output.get("picks", [])
                if picks:
                    reply = "按你的要求把成员档案筛了一遍，这几位顶得上：\\n" + "\\n".join(
                        f"· {item['name']}（{item.get('match', '')}）——{item.get('reason', '')}"
                        for item in picks
                    )
                    if member_output.get("note"):
                        reply += f"\\n\\n补充：{member_output['note']}"
                else:
                    reply = "把档案筛了一遍，暂时没有技能完全对得上的人。可以放宽一点条件，或者先排个培训。"
                result = {
                    "intent": intent, "members": picks,
                    "memories_used": memories, "member_agent": True,
                }
            else:
                rows = connection.execute(
                    "SELECT name,department,role,interests_json,skills_json FROM members WHERE club_id=?",
                    (club_id,),
                ).fetchall()
                members = [{
                    "name": row["name"], "department": row["department"], "role": row["role"],
                    "interests": json.loads(row["interests_json"]),
                    "skills": json.loads(row["skills_json"]),
                } for row in rows]
                reply = (
                    f"当前成员档案中有 {len(members)} 位成员。兴趣和技能只展示成员主动提供且授权用于社团管理的信息。"
                    if members else "目前还没有录入成员档案。请先在成员管理中录入成员自愿提供的兴趣与技能信息。"
                )
                result = {"intent": intent, "members": members, "memories_used": memories}

        else:
            memory_context = "\\n".join(
                f"- {item['occurred_at']}｜{item['category']}｜{item['title']}：{item['summary']}"
                for item in memories
            ) or "暂无匹配的社团历史记忆。"
            llm_messages = [
                {
                    "role": "system",
                    "content": (
                        "你是高校社团管理助手 ClubMind。用中文回答，明确区分已知事实、建议和待确认事项。"
                        "不得虚构学校规定、成员信息或已经执行的操作。未经用户明确确认，不得声称已创建活动、"
                        "发布通知、采购或提交审批。若涉及隐私，仅使用已授权的成员信息。"
                        "你有本会话的完整历史，必须结合历史理解追问、指代和「改成…」「还是那个」这类修正，"
                        "不要每轮都从零开始回答。\\n\\n社团记忆（只能作为有来源的上下文，不相关请忽略）：\\n"
                        + memory_context + context_tail
                    ),
                },
                *history_for_llm,
                {"role": "user", "content": message},
            ]
            llm_reply = await call_llm(llm_messages)
            reply = llm_reply or (
                "我已收到你的需求。当前后端已连接数据库、时间轴检索和基础 Agent 路由。"
                "你可以尝试：策划活动、查询成员兴趣，或回顾上次活动。若需要开放式智能问答，"
                "请在 backend/.env 配置兼容模型的 API Key。"
            )
            result = {"intent": intent, "memories_used": memories, "llm_used": bool(llm_reply)}

        connection.execute(
            "INSERT INTO messages(conversation_id,role,content,channel,created_at) VALUES(?,?,?,?,?)",
            (conversation_id, "assistant", reply, channel, now_iso()),
        )
        connection.execute(
            "UPDATE conversations SET updated_at=? WHERE id=?",
            (now_iso(), conversation_id),
        )
        return jsonify({"conversation_id": conversation_id, "reply": reply, **result, "memory": memory_report})
