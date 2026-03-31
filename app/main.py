import ipaddress
import io
import socket
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from .models import ClientMessage, ServerMessage, validate_message, validate_username
from .websocket_manager import ConnectionManager


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
LOCAL_ONLY_HOSTS = {"127.0.0.1", "localhost", "0.0.0.0", "::1"}

app = FastAPI(title="Offline LAN Chat MVP")
manager = ConnectionManager()

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", include_in_schema=False)
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok"})


def is_shareable_ipv4(address: str) -> bool:
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return False

    return (
        parsed.version == 4
        and parsed.is_private
        and not parsed.is_loopback
        and not parsed.is_link_local
        and not parsed.is_multicast
        and not parsed.is_unspecified
    )


def detect_lan_addresses() -> list[str]:
    addresses: list[str] = []

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 1))
            primary_address = probe.getsockname()[0]
            if is_shareable_ipv4(primary_address):
                addresses.append(primary_address)
    except OSError:
        pass

    try:
        hostname_addresses = socket.gethostbyname_ex(socket.gethostname())[2]
    except socket.gaierror:
        hostname_addresses = []

    for address in hostname_addresses:
        if is_shareable_ipv4(address) and address not in addresses:
            addresses.append(address)

    return addresses


def build_share_urls(port: int, scheme: str) -> list[str]:
    return [f"{scheme}://{address}:{port}" for address in detect_lan_addresses()]


@app.get("/server-info", include_in_schema=False)
async def server_info(request: Request) -> JSONResponse:
    port = request.url.port or (443 if request.url.scheme == "https" else 80)
    request_host = request.url.hostname or ""
    share_urls = build_share_urls(port, request.url.scheme)

    if is_shareable_ipv4(request_host):
        share_url = f"{request.url.scheme}://{request_host}:{port}"
    elif share_urls:
        share_url = share_urls[0]
    elif request_host not in LOCAL_ONLY_HOSTS:
        share_url = str(request.base_url).rstrip("/")
    else:
        share_url = ""

    return JSONResponse(
        {
            "share_url": share_url,
            "share_urls": share_urls,
            "qr_code_url": f"/qr-code.svg?target={share_url}" if share_url else "",
        }
    )


@app.get("/qr-code.svg", include_in_schema=False)
async def qr_code(target: str) -> Response:
    if not target:
        raise HTTPException(status_code=400, detail="Missing target URL.")

    try:
        import segno
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="QR code support is unavailable. Install the project requirements first.",
        ) from exc

    svg_buffer = io.BytesIO()
    segno.make(target, error="M").save(
        svg_buffer,
        kind="svg",
        scale=8,
        border=2,
        dark="#183849",
        light="#ffffff",
        xmldecl=False,
    )
    return Response(content=svg_buffer.getvalue(), media_type="image/svg+xml")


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
