const MAX_USERNAME_LENGTH = 24;
const MAX_MESSAGE_LENGTH = 500;
const USERNAME_PATTERN = /^[A-Za-z0-9][A-Za-z0-9 _-]{1,23}$/;

const state = {
  socket: null,
  username: "",
  reconnectTimer: null,
  intentionalClose: false,
  serverInfo: null,
};

const joinPanel = document.getElementById("joinPanel");
const chatPanel = document.getElementById("chatPanel");
const joinForm = document.getElementById("joinForm");
const messageForm = document.getElementById("messageForm");
const usernameInput = document.getElementById("usernameInput");
const messageInput = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");
const messages = document.getElementById("messages");
const emptyState = document.getElementById("emptyState");
const joinError = document.getElementById("joinError");
const messageError = document.getElementById("messageError");
const statusText = document.getElementById("statusText");
const connectionStatus = document.getElementById("connectionStatus");
const currentUserLabel = document.getElementById("currentUserLabel");
const qrButton = document.getElementById("qrButton");
const qrModal = document.getElementById("qrModal");
const qrCloseButton = document.getElementById("qrCloseButton");
const qrImage = document.getElementById("qrImage");
const shareUrlText = document.getElementById("shareUrlText");
const shareUrlListWrap = document.getElementById("shareUrlListWrap");
const shareUrlList = document.getElementById("shareUrlList");
const qrErrorText = document.getElementById("qrErrorText");


function setStatus(label, mode) {
  statusText.textContent = label;
  connectionStatus.classList.remove("is-online", "is-offline", "is-pending");
  connectionStatus.classList.add(mode);
}


function showJoinError(text) {
  joinError.textContent = text;
}


function showMessageError(text) {
  messageError.textContent = text;
}


function closeQrModal() {
  qrModal.classList.add("hidden");
  qrModal.setAttribute("aria-hidden", "true");
}


function openQrModal() {
  if (!state.serverInfo || !state.serverInfo.share_url || !state.serverInfo.qr_code_url) {
    return;
  }

  qrImage.src = state.serverInfo.qr_code_url;
  qrImage.alt = `QR code for ${state.serverInfo.share_url}`;
  shareUrlText.textContent = state.serverInfo.share_url;
  qrErrorText.textContent = "";

  shareUrlList.innerHTML = "";
  const alternativeUrls = (state.serverInfo.share_urls || []).filter(
    (url) => url !== state.serverInfo.share_url
  );

  if (alternativeUrls.length > 0) {
    alternativeUrls.forEach((url) => {
      const item = document.createElement("li");
      item.textContent = url;
      shareUrlList.appendChild(item);
    });
    shareUrlListWrap.classList.remove("hidden");
  } else {
    shareUrlListWrap.classList.add("hidden");
  }

  qrModal.classList.remove("hidden");
  qrModal.setAttribute("aria-hidden", "false");
}


async function loadServerInfo() {
  try {
    const response = await fetch("/server-info");
    if (!response.ok) {
      throw new Error("Unable to load LAN details.");
    }

    const info = await response.json();
    if (!info.share_url || !info.qr_code_url) {
      qrErrorText.textContent = "LAN sharing info was not detected on this device.";
      return;
    }

    state.serverInfo = info;
    qrButton.classList.remove("hidden");
  } catch (error) {
    qrErrorText.textContent = "Unable to prepare the QR code right now.";
  }
}


function validateUsername(username) {
  const trimmed = username.trim();

  if (trimmed.length < 2) {
    return "Username must be at least 2 characters.";
  }

  if (trimmed.length > MAX_USERNAME_LENGTH) {
    return "Username must be 24 characters or fewer.";
  }

  if (!USERNAME_PATTERN.test(trimmed)) {
    return "Use letters, numbers, spaces, hyphens, or underscores.";
  }

  return "";
}


function validateMessage(text) {
  const trimmed = text.trim();

  if (!trimmed) {
    return "Message cannot be empty.";
  }

  if (trimmed.length > MAX_MESSAGE_LENGTH) {
    return "Message must be 500 characters or fewer.";
  }

  return "";
}


function formatTime(isoTimestamp) {
  const date = new Date(isoTimestamp);

  if (Number.isNaN(date.getTime())) {
    return "";
  }

  return date.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}


function removeEmptyState() {
  if (emptyState && emptyState.parentNode) {
    emptyState.parentNode.removeChild(emptyState);
  }
}


function addMessage(message) {
  removeEmptyState();

  const wrapper = document.createElement("article");
  wrapper.className = "message";

  if (message.type === "system") {
    wrapper.classList.add("system");
  } else if (message.type === "error") {
    wrapper.classList.add("error");
  } else if (message.username === state.username) {
    wrapper.classList.add("self");
  }

  if (message.type === "chat") {
    const head = document.createElement("div");
    head.className = "message-head";

    const user = document.createElement("span");
    user.className = "message-user";
    user.textContent = message.username || "Unknown";

    const time = document.createElement("span");
    time.className = "message-time";
    time.textContent = formatTime(message.timestamp);

    head.appendChild(user);
    head.appendChild(time);
    wrapper.appendChild(head);
  } else {
    const time = document.createElement("div");
    time.className = "message-time";
    time.textContent = formatTime(message.timestamp);
    wrapper.appendChild(time);
  }

  const body = document.createElement("div");
  body.className = "message-text";
  body.textContent = message.text;
  wrapper.appendChild(body);

  messages.appendChild(wrapper);
  messages.scrollTop = messages.scrollHeight;
}


function enableComposer(enabled) {
  messageInput.disabled = !enabled;
  sendButton.disabled = !enabled;

  if (enabled) {
    messageInput.focus();
  }
}


function connect() {
  if (!state.username) {
    return;
  }

  clearTimeout(state.reconnectTimer);
  setStatus("Connecting...", "is-pending");
  showJoinError("");
  showMessageError("");
  enableComposer(false);

  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  const socketUrl = `${protocol}://${window.location.host}/ws?username=${encodeURIComponent(state.username)}`;
  const socket = new WebSocket(socketUrl);
  state.socket = socket;

  socket.addEventListener("open", () => {
    joinPanel.classList.add("hidden");
    chatPanel.classList.remove("hidden");
    currentUserLabel.textContent = `You: ${state.username}`;
    setStatus("Connected", "is-online");
    enableComposer(true);
  });

  socket.addEventListener("message", (event) => {
    try {
      const payload = JSON.parse(event.data);
      addMessage(payload);
    } catch (error) {
      showMessageError("Received an unreadable server message.");
    }
  });

  socket.addEventListener("close", (event) => {
    if (state.socket === socket) {
      state.socket = null;
    }

    enableComposer(false);

    if (state.intentionalClose) {
      setStatus("Disconnected", "is-offline");
      return;
    }

    if (event.code === 1008) {
      joinPanel.classList.remove("hidden");
      chatPanel.classList.add("hidden");
      setStatus("Connection rejected", "is-offline");
      showJoinError(event.reason || "Connection rejected by server.");
      return;
    }

    setStatus("Disconnected", "is-offline");
    showMessageError("Connection lost. Trying again in 2 seconds...");
    state.reconnectTimer = window.setTimeout(connect, 2000);
  });

  socket.addEventListener("error", () => {
    setStatus("Connection issue", "is-offline");
  });
}


joinForm.addEventListener("submit", (event) => {
  event.preventDefault();

  const username = usernameInput.value.trim();
  const error = validateUsername(username);

  if (error) {
    showJoinError(error);
    return;
  }

  state.username = username;
  state.intentionalClose = false;
  connect();
});


messageForm.addEventListener("submit", (event) => {
  event.preventDefault();

  const text = messageInput.value.trim();
  const error = validateMessage(text);

  if (error) {
    showMessageError(error);
    return;
  }

  if (!state.socket || state.socket.readyState !== WebSocket.OPEN) {
    showMessageError("Not connected yet.");
    return;
  }

  state.socket.send(JSON.stringify({ text }));
  messageInput.value = "";
  showMessageError("");
});


usernameInput.addEventListener("input", () => showJoinError(""));
messageInput.addEventListener("input", () => showMessageError(""));


window.addEventListener("beforeunload", () => {
  state.intentionalClose = true;
  clearTimeout(state.reconnectTimer);

  if (state.socket) {
    state.socket.close(1000, "Page closed");
  }
});

qrButton.addEventListener("click", openQrModal);
qrCloseButton.addEventListener("click", closeQrModal);
qrModal.addEventListener("click", (event) => {
  if (event.target === qrModal) {
    closeQrModal();
  }
});
window.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !qrModal.classList.contains("hidden")) {
    closeQrModal();
  }
});


setStatus("Disconnected", "is-offline");
loadServerInfo();
