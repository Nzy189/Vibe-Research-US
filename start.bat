@echo off
REM 一键启动前端和后端
REM 后端：uvicorn on port 8900
REM 前端：vite on port 5899

echo Starting backend and frontend...
echo.

REM 启动后端（在新窗口中运行）
start "Vibe-Research Backend" cmd /k "cd /d %~dp0backend && .venv\Scripts\python -m uvicorn app:app --port 8900 --reload"

REM 等待后端启动
timeout /t 2 /nobreak >nul

REM 启动前端（在新窗口中运行）
start "Vibe-Research Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo Both servers starting in separate windows...
echo Backend: http://localhost:8900
echo Frontend: http://localhost:5899
echo.
echo Press any key to exit this window...
pause >nul
