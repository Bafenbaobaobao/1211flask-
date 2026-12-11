@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 1
title ClubMind Backend :8000

rem 用项目自带 venv；部署目录含空格，这里刻意使用相对路径，
rem 避免「绝对路径没加引号」导致 cmd 把路径从空格处截断、python 根本起不来
set "PY=..\..\venv\Scripts\python.exe"

if not exist "%PY%" (
  echo [错误] 未找到项目虚拟环境 venv\Scripts\python.exe
  echo        请先双击上级目录的 start_clubmind.bat 选择 [5] 安装依赖
  pause
  exit /b 1
)
if not exist "main.py" (
  echo [错误] 当前目录缺少后端入口 main.py
  pause
  exit /b 1
)
if not exist ".env" (
  echo [提示] 缺少 .env，先从 .env.example 复制一份；LLM 相关密钥需自行填写
  copy /y ".env.example" ".env" >nul
)

rem 端口已被占用时不要再起一个 uvicorn，否则只会报错退出并留下一个空窗口
netstat -ano -p tcp | findstr /c:":8000 " | findstr /c:"LISTENING" >nul 2>&1
if not errorlevel 1 (
  echo [跳过] 8000 端口已有服务在监听，本脚本不再重复启动。
  echo        如需加载新代码，请用 restart_backend.bat 或主启动器的 [7] 再 [1]。
  echo.
  echo 当前健康接口:
  curl -s -m 4 http://127.0.0.1:8000/api/health
  echo.
  pause
  exit /b 0
)

rem 清掉工具会话遗留的失效代理：坏代理会让对话接口变 502
set "HTTP_PROXY="
set "HTTPS_PROXY="
set "http_proxy="
set "https_proxy="
set "ALL_PROXY="
set "all_proxy="

echo ============================================================
echo   ClubMind 后端 FastAPI   0.0.0.0:8000
echo.
echo   刻意不使用 --reload：
echo   uvicorn 的 reload 会监视整个 backend 目录，而程序运行时会写
echo   data/clubmind.db 与 __pycache__ 等文件，写一次就触发一次重启，
echo   表现为后端反复启动、API 一直连不上、CPU 占用高、电脑发烫。
echo   开发调试如需热更新，请改用专门的配置并排除 data 与缓存目录。
echo ============================================================
echo   此窗口不要关闭，关掉后端就下线
echo.
"%PY%" -m uvicorn main:app --host 0.0.0.0 --port 8000
echo.
echo 后端已退出（code %errorlevel%），按任意键关闭窗口...
pause >nul
