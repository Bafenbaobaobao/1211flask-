# ClubMind AI — 网页端（前端 + 后端）

高校社团多智能体管理平台「这团我熟」的**网页端完整源码**，从三端部署包中单独整理出来，用于上传 GitHub 保存。

- 前端：Next.js 14 + React 18 + TypeScript，端口 **3000**
- 后端：FastAPI + SQLite + 多 Agent 编排 / 长期记忆，端口 **8000**
- 接口文档：`http://127.0.0.1:8000/docs`，健康检查：`http://127.0.0.1:8000/api/health`

详细的三端文件归属见 [文件归属说明.md](文件归属说明.md)，上传方式见 [上传到GitHub指南.md](上传到GitHub指南.md)。

## 目录结构

```
clubmind-frontend/          网页端项目根（保持原层级，脚本路径可直接用）
├── app/                    页面路由：/  /assistant /timeline /club /events
│                            /members /finance /collaboration /knowledge
│                            /settings /tutorials  + globals.css / layout.tsx
├── components/             11 个 UI 组件（Dashboard、Assistant、Sidebar…）
├── lib/                    api-base.ts（后端地址）、clubmind-store.ts（共享状态）
├── public/                 校徽图片、sync-check.html
├── package.json 等          Node 依赖与构建配置
├── frontend.env.example     复制为 .env.local（NEXT_PUBLIC_API_BASE_URL）
└── backend/                FastAPI 后端
    ├── main.py              API 入口（约 44KB，全部业务接口）
    ├── agents.py            多 Agent 编排
    ├── llm_client.py        OpenAI 兼容模型调用
    ├── daily_planner.py     每日计划/提醒
    ├── tts.py               语音合成
    ├── add_members.py / seed_demo.py / seed_knowledge.py   数据初始化
    ├── .env.example         复制为 .env 后填写 LLM_API_KEY（可不填，走规则演示模式）
    └── data/                运行时 SQLite 与语音缓存目录（.gitkeep 占位）
```

## 快速启动（Windows）

双击根目录 **`start_web.bat`** 即可：自动建 Python 虚拟环境、装依赖、生成 `.env` 与 `.env.local`，并分别弹出后端 8000、前端 3000 两个窗口。

手动启动（等价）：

```bash
# 终端 1：后端
python -m venv venv
venv/Scripts/python.exe -m pip install -r requirements.txt
cd clubmind-frontend/backend
copy .env.example .env
../../venv/Scripts/python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000

# 终端 2：前端
cd clubmind-frontend
copy frontend.env.example .env.local
npm install
npm run dev
```

浏览器打开 `http://localhost:3000`。

> 不要给 uvicorn 加 `--reload`：程序运行时会写 `data/clubmind.db` 和 `__pycache__`，文件监听会导致后端反复重启、API 连不上。

## 依赖与数据说明

- `node_modules/`、`venv/`、`.next/`、`__pycache__/` 均不入库，用上面的命令重建。
- `backend/data/clubmind.db` 与 `data/tts/*.wav` 是运行时产物，不入库；首次部署运行 `seed_demo.py`、`seed_knowledge.py`、`add_members.py` 可重建演示数据。若确实要保存当前数据库，把它复制进 `backend/data/` 后再上传（注意 `.gitignore` 已忽略 `*.db`，需 `git add -f`）。
- 真实密钥文件 `backend/.env` 已排除，只保留空值模板 `.env.example`。**不要把密钥提交到公开仓库。**

## 功能范围

前端：Dashboard 今日简报、AI 助手、时间轴记忆、社团档案、活动管理、成员名录、财务物资、宣传会议、设置、教程等 11 个路由页面，含跨模块联动（`lib/clubmind-store.ts`）。

后端：clubs / members / events / tasks / records / memories / conversations / messages / pending_actions 数据模型；规则型意图路由（活动策划、记忆检索、成员查询）；可选 LLM 对话；「先提案 → 用户确认 → 再写库」的 human-in-the-loop 流程；前端确认后回拉 events/records/tasks/memories。

完整 API 清单与两阶段工作流测试步骤见 `clubmind-frontend/README.md`。
