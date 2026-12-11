# ClubMind Flask 迁移记录

## 当前阶段：应用骨架、健康检查与首批只读业务接口

原 FastAPI 的 `main.py` 保持不变。Flask 版本通过独立的 application factory、Blueprint 和 service 模块逐步迁移接口。

### 已迁移接口

| Method | Path | 用途 |
|---|---|---|
| GET | `/api/health` | 服务与 SQLite 健康检查 |
| GET | `/api/clubs/<club_id>` | 查询单个社团 |
| GET | `/api/events?club_id=1` | 查询社团活动 |
| GET | `/api/members?club_id=1` | 查询社团成员 |

### 当前目录结构

```text
backend/
├── app.py
├── main.py
├── flask_app/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── health.py
│   │   ├── clubs.py
│   │   ├── events.py
│   │   └── members.py
│   └── services/
│       ├── __init__.py
│       ├── club_service.py
│       ├── event_service.py
│       └── member_service.py
└── tests/
    ├── test_health.py
    └── test_read_api.py
```

### 运行测试

在 backend 目录执行：

```powershell
python -m unittest discover -s tests -v
```

测试使用临时 SQLite 数据库，不会修改真实的 `data/clubmind.db`。

### API 契约约定

- 保留原 FastAPI 的 URL、HTTP method、查询参数默认值和 JSON 字段。
- `GET /api/clubs/<club_id>` 未找到社团时返回 HTTP 404 和 `{"detail":"社团不存在"}`。
- 成员响应保留原有 `interests_json`、`skills_json` 字段，并额外提供解析后的 `interests`、`skills` 数组。
- 当前只迁移 GET 只读接口；POST/DELETE 写操作待事务管理和请求校验准备好后再迁移。

### 数据保护

Flask 只读取配置指定的 SQLite 文件。自动化测试使用临时数据库。不要在迁移完成前删除 FastAPI 的 `main.py` 或原数据库备份。
