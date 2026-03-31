import asyncio

from fastapi import WebSocket

from .models import ServerMessage


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[WebSocket, str] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, username: str) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[websocket] = username

    async def disconnect(self, websocket: WebSocket) -> str | None:
        async with self._lock:
            return self._connections.pop(websocket, None)

    async def online_count(self) -> int:
        async with self._lock:
            return len(self._connections)

    async def send_personal_message(
        self,
        websocket: WebSocket,
        message: ServerMessage,
    ) -> None:
        await websocket.send_json(self._serialize_message(message))

    async def broadcast(self, message: ServerMessage) -> None:
        payload = self._serialize_message(message)

        async with self._lock:
            recipients = list(self._connections.keys())

        stale_connections: list[WebSocket] = []

        for websocket in recipients:
            try:
                await websocket.send_json(payload)
            except Exception:
                stale_connections.append(websocket)

        for websocket in stale_connections:
            await self.disconnect(websocket)

    async def broadcast_system_message(self, text: str) -> None:
        await self.broadcast(ServerMessage(type="system", text=text))

    async def broadcast_chat_message(self, username: str, text: str) -> None:
        await self.broadcast(
            ServerMessage(type="chat", username=username, text=text)
        )

    @staticmethod
    def _serialize_message(message: ServerMessage) -> dict:
        if hasattr(message, "model_dump"):
            return message.model_dump(mode="json")
        return message.dict()
