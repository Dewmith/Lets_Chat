# Offline LAN Chat MVP

A simple browser-based chat app for the same local network using FastAPI, WebSockets, and plain HTML/CSS/JavaScript.

## Features

- Username selection before joining
- Single shared room
- Real-time message broadcast
- System join and leave messages
- Server-generated timestamps
- Connection status indicator
- LAN QR popup for quick phone joining
- Client-side and server-side input validation
- Graceful disconnect handling with automatic reconnect attempts
- Responsive layout for phones and laptops

## Project Structure

```text
app/
  main.py
  models.py
  websocket_manager.py
  static/
    index.html
    style.css
    app.js
requirements.txt
README.md
```

## Setup

Create a virtual environment, install the dependencies, and run the server:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## Run

Start the app on all network interfaces:

```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then open the chat in a browser on the host machine:

```text
http://127.0.0.1:8000
```

On a desktop or laptop browser, a QR popup will appear automatically once per page load if the app can detect a LAN address. You can close it without affecting the chat, and reopen it later with the `Show QR` button.

## LAN Testing

1. Connect the host machine and test devices to the same Wi-Fi network.
2. Run `ipconfig` on the host machine and find the IPv4 address for the active Wi-Fi adapter.
3. If Windows Firewall prompts you, allow Python on private networks.
4. Open `http://HOST_IP:8000` on another phone or laptop on the same LAN.
5. Or scan the QR code shown on the host machine from a phone camera.
6. Join the room with different usernames on two devices.
7. Send messages from each device and confirm they appear instantly on the other device.

Example LAN URL:

```text
http://192.168.1.25:8000
```

## Notes

- The server intentionally binds to `0.0.0.0` so other devices on the same network can reach it.
- This MVP keeps everything in memory. Restarting the server clears the chat state.
- No internet or cloud services are required after dependencies are installed.

## Extension Ideas

- Add multiple rooms
- Show a live participant list
- Persist message history to a local file or SQLite
- Add private messages
- Add QR code sharing for the LAN URL
- Package it as a desktop app with a system tray launcher
