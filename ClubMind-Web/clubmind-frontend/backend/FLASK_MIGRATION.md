# ClubMind Flask 迁移记录

## 当前阶段：应用骨架与健康检查

本阶段新增 Flask 应用入口和应用工厂，原有 FastAPI 的 `main.py` 保持不变。两个版本暂时并存，迁移期间不要删除或覆盖旧入口。

### 新增结构

```text
backend/
├── app.py
├── main.py                 # 原 FastAPI 入口，暂时保留
├── flask_app/
│   ├── __init__.py         # Flask application factory
│   ├── config.py           # .env 与应用配置
│   ├── database.py         # 请求级 SQLite 连接
│   └── routes/
│       ├── __init__.py
│       └── health.py       # GET /api/health
└── tests/
    └── test_health.py
```

### 安装依赖

在项目根目录或 backend 目录执行对应 requirements 安装命令。当前阶段保留 FastAPI/Uvicorn 依赖，避免旧服务无法运行；Flask 依赖已追加，待全部接口迁移完成后再清理旧依赖。

### 启动 Flask

在 `ClubMind-Web/clubmind-frontend/backend` 目录执行：

```powershell
python -m pip install -r requirements.txt
python app.py
```

默认监听 `0.0.0.0:8000`。健康检查地址：

```text
http://127.0.0.1:8000/api/health
```

### 运行测试

仍在 backend 目录执行：

```powershell
python -m unittest discover -s tests -v
```

测试覆盖：正常读取 SQLite 中的社团数量，以及数据库文件缺失时返回 503 且不擅自创建空数据库。

### 数据保护

- 原数据库默认路径仍为 `backend/data/clubmind.db`，也可通过 `DATABASE_PATH` 指定。
- Flask 健康检查只读取数据库，不执行建表、清空或种子数据导入。
- 请在本地迁移前复制备份 `backend/data/clubmind.db`。
- 不要把真实 `.env`、API Key 或本地数据库提交到公开仓库。
- 只有在 Flask 版本完成全部接口验收后，才考虑移除 FastAPI/Uvicorn 依赖。

## 后续迁移顺序

1. 数据库 schema 初始化与数据访问层。
2. clubs、events、members、records、memories、tasks CRUD。
3. Agent 对话、待确认操作、会话历史与编排追踪。
4. 每日晨报调度与 TTS。
5. 前端联调、回归测试和旧 FastAPI 下线。
