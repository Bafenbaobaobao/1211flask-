# ClubMind Flask 迁移记录

## 当前阶段：应用骨架、业务只读接口、AI 助手与会话接口

原 FastAPI 的 `main.py` 保持不变。Flask 版本使用 application factory、Blueprint、service 和 SQLite 事务管理逐步迁移接口。

### 已迁移接口

| Method | Path | 用途 |
|---|---|---|
| GET | `/api/health` | 服务与 SQLite 健康检查 |
| GET | `/api/clubs/<club_id>` | 查询单个社团 |
| GET | `/api/events` | 查询社团活动 |
| GET | `/api/members` | 查询社团成员 |
| GET | `/api/records` | 查询业务记录 |
| GET | `/api/tasks` | 查询待办任务 |
| GET | `/api/memories` | 查询长期记忆 |
| GET | `/api/knowledge` | 查询专业知识库 |
| POST | `/api/assistant/chat` | AI 助手对话、规则路由、Agent 编排与确认操作 |
| GET | `/api/conversations` | 查询历史会话 |
| GET | `/api/conversations/<conversation_id>` | 恢复指定会话 |
| GET | `/api/conversations/<conversation_id>/messages` | 查询会话消息 |
| GET | `/api/runs/<run_id>` | 查询 Agent 执行轨迹 |

### 目录结构

```text
backend/
├── app.py
├── main.py                         # 原 FastAPI，保留
├── agents.py                       # 复用原 Agent 编排
├── llm_client.py                   # 复用原模型客户端
├── flask_app/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py                 # 请求级连接与事务
│   ├── routes/
│   │   ├── health.py
│   │   ├── clubs.py
│   │   ├── events.py
│   │   ├── members.py
│   │   ├── data.py
│   │   ├── assistant.py
│   │   └── conversations.py
│   └── services/
│       ├── club_service.py
│       ├── event_service.py
│       ├── member_service.py
│       └── assistant_service.py
└── tests/
    ├── test_health.py
    ├── test_read_api.py
    └── test_assistant_api.py
```

### AI 助手行为

- 沿用原有 `agents.py` 的专业 Agent 编排与规则兜底。
- 沿用 SQLite 中的会话、消息、长期记忆、待确认操作和 Agent 运行记录。
- 沿用原有意图分类：活动策划、记忆检索、知识问答、成员查询、通用对话。
- 活动方案先进入待确认状态；用户确认后才写入活动、记录、任务和长期记忆。
- 未配置 LLM 时，规则流程仍可工作；开放式问答返回明确的本地兜底回复。

### 安装与测试

在 backend 目录执行：

```powershell
python -m unittest discover -s tests -v
```

测试使用临时 SQLite 数据库，不会修改真实的 `data/clubmind.db`。

### 事务与数据保护

写操作通过 `transaction()` 提交；发生异常时回滚。原 FastAPI 入口和原数据库备份继续保留。

## 实验四：社团活动管理

在 `backend` 目录执行以下命令，用浏览器打开 <http://127.0.0.1:8000/lab4/events>。

```powershell
python -m pip install -r requirements.txt
python -m flask --app app run --host 127.0.0.1 --port 8000
```

实验包含活动列表、发布表单、活动详情和报名表单。活动和报名分别写入
`instance/lab4/activities.json` 和 `instance/lab4/signups.json`，初始两场活动为虚构数据。
验收时使用虚构学号，例如 `20260000001`。发布时填写 1 人的名额，可以依次演示成功报名、
同一学号重复报名和另一学号提交时的满额校验。

本模块用于本地教学演示。JSON 写入采用原子替换，提交时在同一进程内锁定读写。
启动实验页面只需要 Python 依赖，运行验收用例使用上文的 unittest 命令。
