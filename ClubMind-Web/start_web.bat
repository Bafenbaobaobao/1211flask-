@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 1
title ClubMind Web - 网页端前后端启动器

set "ROOT=%~dp0"
set "FRONTEND=%ROOT%clubmind-frontend"
set "BACKEND=%FRONTEND%\backend"
set "PY=%ROOT%venv\Scripts\python.exe"

echo ============================================================
echo   ClubMind 网页端  前端 :3000  /  后端 FastAPI :8000
echo ============================================================
echo.

rem ---- 1. 后端 Python 环境与依赖 ----
if not exist "%PY%" (
  echo  [1/4] 首次运行，创建 Python 虚拟环境...
  python -m venv "%ROOT%venv" || (echo [错误] 请先安装 Python 3.10+ & pause & exit /b 1)
)
"%PY%" -m pip install -r "%ROOT%requirements.txt" -i https://mirrors.aliyun.com/pypi/simple --disable-pip-version-check -q
if not exist "%BACKEND%\.env" (
  echo  [2/4] 生成后端配置文件 .env（密钥请自行填写）
  copy /y "%BACKEND%\.env.example" "%BACKEND%\.env" >nul
)

rem ---- 2. 前端 Node 依赖 ----
if not exist "%FRONTEND%\node_modules" (
  echo  [3/4] 首次运行，安装前端依赖（约 1-3 分钟）...
  pushd "%FRONTEND%"
  call npm install --registry=https://registry.npmmirror.com || (popd & echo [错误] npm 安装失败 & pause & exit /b 1)
  popd
)
if not exist "%FRONTEND%\.env.local" (
  copy /y "%FRONTEND%\frontend.env.example" "%FRONTEND%\.env.local" >nul
)

rem ---- 3. 启动两个服务（各开一个窗口，关闭窗口即停止服务）----
echo  [4/4] 启动服务...
start "ClubMind-Backend :8000" /D "%BACKEND%" cmd /k "..\..\venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000"
start "ClubMind-Frontend :3000" /D "%FRONTEND%" cmd /k "npm run dev -- -H 0.0.0.0 -p 3000"

echo.
echo   网页端   http://localhost:3000
echo   接口文档 http://127.0.0.1:8000/docs
echo   健康检查 http://127.0.0.1:8000/api/health
echo.
echo  首次编译约需 10-30 秒；两个服务窗口请勿关闭。
pause
