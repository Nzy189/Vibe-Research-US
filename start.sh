#!/bin/bash
# 一键启动前端和后端
# 后端：uvicorn on port 8900
# 前端：vite on port 5899

echo "Starting backend and frontend..."
echo

# 启动后端（后台运行）
cd backend
.venv/Scripts/python -m uvicorn app:app --port 8900 --reload &
BACKEND_PID=$!
cd ..

# 等待后端启动
sleep 2

# 启动前端（后台运行）
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo
echo "Both servers starting..."
echo "Backend: http://localhost:8900"
echo "Frontend: http://localhost:5899"
echo
echo "Press Ctrl+C to stop both servers..."

# 捕获 Ctrl+C 并清理子进程
trap "echo 'Stopping servers...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT

# 等待子进程
wait
