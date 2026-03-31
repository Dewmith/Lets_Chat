from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from .models import ClientMessage, ServerMessage, validate_message, validate_username
from .websocket_manager import ConnectionManager


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Offline LAN Chat MVP")
manager = ConnectionManager()

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", include_in_schema=False)
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok"})


@app.websocket("/ws")
async def chat_socket(websocket: WebSocket) -> None:
    try:
        username = validate_username(websocket.query_params.get("username", ""))
    except ValueError as exc:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason=str(exc),
        )
        return

    await manager.connect(websocket, username)
    online_count = await manager.online_count()

    await manager.send_personal_message(
        websocket,
        ServerMessage(
            type="system",
            text=f"You joined as {username}. {online_count} user(s) online.",
        ),
    )
    await manager.broadcast_system_message(f"{username} joined the chat.")

    try:
        while True:
            try:
                payload = await websocket.receive_json()
                incoming = ClientMessage(**payload)
                text = validate_message(incoming.text)
            except WebSocketDisconnect:
                raise
            except (ValidationError, ValueError, TypeError):
                await manager.send_personal_message(
                    websocket,
                    ServerMessage(
                        type="error",
                        text="Messages must contain 1 to 500 non-space characters.",
                    ),
                )
                continue

            await manager.broadcast_chat_message(username, text)
    except WebSocketDisconnect:
        pass
    finally:
        departed_user = await manager.disconnect(websocket)
        if departed_user:
            await manager.broadcast_system_message(f"{departed_user} left the chat.")
