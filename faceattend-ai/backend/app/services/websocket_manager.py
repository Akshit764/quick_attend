from __future__ import annotations

from collections import defaultdict
from typing import Any

from fastapi import WebSocket


class AttendanceWebSocketManager:
    def __init__(self) -> None:
        self._connections: dict[int, list[WebSocket]] = defaultdict(list)

    async def connect(self, session_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[session_id].append(websocket)

    def disconnect(self, session_id: int, websocket: WebSocket) -> None:
        conns = self._connections.get(session_id, [])
        if websocket in conns:
            conns.remove(websocket)
        if not conns and session_id in self._connections:
            del self._connections[session_id]

    async def broadcast(self, session_id: int, payload: dict[str, Any]) -> None:
        conns = list(self._connections.get(session_id, []))
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(session_id, ws)


ws_manager = AttendanceWebSocketManager()
