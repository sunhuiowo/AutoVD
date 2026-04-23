#!/bin/bash
set -e

cd "$(dirname "$0")"

echo "Stopping Data Pool System..."

# Kill backend (uvicorn / FastAPI)
pkill -f "uvicorn main:app" 2>/dev/null && echo "  Backend stopped" || echo "  Backend not running"

# Kill frontend dev server (vite / node)
pkill -f "vite" 2>/dev/null && echo "  Frontend stopped" || echo "  Frontend not running"

echo ""
echo "All services stopped."
