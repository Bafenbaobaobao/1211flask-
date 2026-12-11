# ClubMind AI Frontend

高校社团多智能体智能管理平台前端原型。

## 环境要求
- Node.js 18.17 或更高版本
- npm

## 启动项目
```bash
npm install
npm run dev
```
浏览器访问 `http://localhost:3000`。

## 页面路由
- `/`：Dashboard 首页
- `/assistant`：AI Assistant 统一聊天入口
- `/timeline`：社团时间轴与长期记忆浏览
- `/club`：社团档案、组织架构与制度管理
- `/events`：活动全流程管理
- `/members`：成员名录与兴趣/参与信息
- `/finance`：采购、预算、报销与物资记录
- `/collaboration`：宣传内容、通知与会议纪要

## 已实现的前端能力
- 简约浅色视觉体系，采用校徽蓝与金色点缀
- 全站字体规范 v1.2：正文基准 14px，辅助信息通常为 11–12px
- 左侧固定导航与页面路由
- Dashboard：今日简报、重点任务、未来日程、AI 建议
- AI Assistant：统一聊天入口、快捷提示、自动调度/指定 Agent 模式的交互原型
- Timeline：时间轴事件、搜索、时间范围和类型筛选、记忆展开与收藏
- 社团管理：基础档案、组织架构、制度与审批文件列表
- 活动管理：活动列表、活动流程提示、状态筛选和新增活动
- 成员管理：成员列表、成员类别筛选和新增成员
- 物资与财务：预算概览、采购/报销/库存记录和新增申请
- 宣传与会议：会议纪要、推文、通知内容入口和记录管理
- 模块通用交互：关键词搜索、状态筛选、分类标签、详情展开、新建记录弹窗
- 基础响应式布局

## 当前限制
所有业务记录、统计数字和成员信息均为前端演示数据。新增记录只保存在当前页面状态中，刷新后不会保留。聊天、AI 建议、Agent 调度、审批、文件导出、会议转写、通知发布尚未连接真实后端或外部平台。正式使用前需要接入数据库、身份认证、角色权限、文件存储、审计日志和模型服务。

## 后续开发
1. 页面联动与跨模块数据关系
2. 数据持久化与后端 API
3. AI Agent 调度、时间轴记忆检索与自动总结
4. 前端整体验收与演示流程


## Phase 5 – 跨模块联动原型
- 新增共享工作区数据层：`lib/clubmind-store.ts`
- 浏览器 localStorage 保存业务记录、待办和时间轴记忆；同一浏览器内页面通过自定义事件同步更新。
- 从活动管理新建活动时，自动在物资与财务生成预算/采购核对记录，在宣传与会议生成宣传草稿，同时生成跨模块待办与时间轴记忆。
- AI 助手可识别“策划/组织/创建/安排 + 活动/交流会/工作坊/演出”等基础表达，触发本地活动工作流演示。
- Dashboard 显示由活动工作流产生的跨模块待办。
- Timeline 读取共享记忆层中的新事件，与原有演示记忆合并展示。

### Phase 5 当前边界
此阶段是浏览器端的规则型工作流演示，不是真正的 LLM Agent 编排。数据保存在当前浏览器的 localStorage，不会自动跨设备同步，也没有用户登录、角色权限或云端备份。AI 助手的意图识别使用前端规则，不会自动联系成员、发布 QQ/微信群消息、提交学校审批或实际采购。正式版本需由后端 API、数据库、模型服务和经过授权的第三方连接器实现。


# Phase 6 – Backend, database, Agent routing and long-term memory

## Architecture
- Frontend: Next.js 14 + React 18.
- Backend: FastAPI + SQLite (`backend/main.py`).
- Data model: clubs, members, events, tasks, records, memories, conversations, messages, pending_actions.
- Agent orchestration: rule-based intent router for event planning, memory retrieval and member lookup; optional OpenAI-compatible model call for general dialogue.
- Long-term memory: records timestamp, category, title, summary, source, tags and related business object. The memory endpoint supports keyword-based retrieval.
- Human-in-the-loop: event creation is proposed first; only after the user clicks “确认创建活动草案” is the event and its related records/tasks/memory written to SQLite.
- Frontend sync: after a confirmed backend workflow, frontend pulls events, records, tasks and memories into the local cross-module view.

## Start on Windows / PyCharm

### Terminal 1 – Start FastAPI
Open a terminal in the project root and run:
```powershell
cd backend
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```
If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal and activate again.

Do NOT add `--reload` here: the app writes `data/clubmind.db` and `__pycache__` at runtime, so the file watcher keeps restarting the server (API unreachable, high CPU). Bind `0.0.0.0` instead of `127.0.0.1` so LAN / mini-program clients can reach port 8000. On Windows, prefer the one-key launcher `start_clubmind.bat` in the `clubmind/` folder.

The backend API docs are at `http://127.0.0.1:8000/docs`; health check: `http://127.0.0.1:8000/api/health`.

### Terminal 2 – Start Next.js
In a second PyCharm terminal, return to the project root:
```powershell
cd ..
copy frontend.env.example .env.local
npm install
npm run dev
```
If you already have `.env.local`, check that it contains:
```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```
Open `http://localhost:3000`.

### Optional model API configuration
Edit `backend/.env` and fill in `LLM_API_KEY`. Keep this key only in the backend `.env`; do not put it in a `NEXT_PUBLIC_` variable or frontend code. The model connection uses the OpenAI-compatible `/chat/completions` endpoint. With no key, rule-based workflows and database features still work.

## API endpoints
- `GET /api/health`
- `GET /api/clubs/{club_id}`
- `GET/POST /api/events`
- `GET/POST /api/members`
- `GET/POST /api/records`
- `GET /api/tasks`
- `GET /api/memories?club_id=1&q=关键词`
- `POST /api/assistant/chat`
- `GET /api/conversations/{conversation_id}/messages`

## Test the two-stage workflow
1. Open AI Assistant.
2. Enter: `帮我策划一场音乐剧主题交流活动`
3. The backend returns a proposal and asks for confirmation. No database writes for the event workflow occur yet.
4. Click `确认创建活动草案`.
5. The backend writes one event, two linked records, two tasks and one timeline memory into SQLite.
6. Check the dashboard, Events/Finance/Collaboration modules, Timeline and `/docs`.

## Phase 6 boundaries / production checklist
This is a local development prototype, not a production deployment. The SQLite database persists on this computer, but there is no login, multi-user authorization, encryption-at-rest, backup/restore, audit approval workflow, rate limiting or production secret management. Agent intent routing is currently a transparent rule-based router, not an autonomous multi-agent planner. The LLM is optional and currently used for general responses; high-impact operations require explicit confirmation. Member interest/skill records should only be stored and queried with the member's informed consent. Before real campus deployment, add authentication/RBAC, migrations, audit logs, data retention controls, secure file storage, backups and approved campus integrations.
