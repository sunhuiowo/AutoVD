"""WebSocket connection manager"""
import asyncio
import json
from typing import Dict, Set
from fastapi import WebSocket


class WSManager:
    """Singleton WebSocket manager"""

    def __init__(self):
        self._connections: Dict[str, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, job_id: str):
        await websocket.accept()
        async with self._lock:
            if job_id not in self._connections:
                self._connections[job_id] = set()
            self._connections[job_id].add(websocket)

    async def disconnect(self, websocket: WebSocket, job_id: str):
        async with self._lock:
            if job_id in self._connections:
                self._connections[job_id].discard(websocket)
                if not self._connections[job_id]:
                    del self._connections[job_id]

    async def broadcast(self, job_id: str, message: dict):
        message_str = json.dumps(message)
        async with self._lock:
            if job_id not in self._connections:
                return
            dead = set()
            for ws in self._connections[job_id]:
                try:
                    await ws.send_text(message_str)
                except Exception:
                    dead.add(ws)
            for ws in dead:
                self._connections[job_id].discard(ws)

    async def send_ping(self, websocket: WebSocket):
        try:
            await websocket.send_text(json.dumps({"type": "ping"}))
        except Exception:
            pass


ws_manager = WSManager()