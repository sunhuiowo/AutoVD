#!/bin/bash
set -e

cd "$(dirname "$0")"

echo "Starting Data Pool System..."

# Start backend
echo "[1/2] Starting backend on port 8000..."
cd backend
../.venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!
cd ..

# Start frontend dev server
echo "[2/2] Starting frontend on port 5173..."
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "Data Pool System started!"
echo "  Frontend: http://localhost:5173"
echo "  Backend:  http://localhost:8000"
echo ""
echo "To stop: ./stop.sh"
