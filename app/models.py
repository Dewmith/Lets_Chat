import re
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


MIN_USERNAME_LENGTH = 2
MAX_USERNAME_LENGTH = 24
MAX_MESSAGE_LENGTH = 500

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]{1,23}$")


def current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


class ClientMessage(BaseModel):
    text: str


class ServerMessage(BaseModel):
    type: Literal["chat", "system", "error"]
    text: str
    username: str | None = None
    timestamp: str = Field(default_factory=current_timestamp)


def validate_username(raw_username: str) -> str:
    username = (raw_username or "").strip()

    if len(username) < MIN_USERNAME_LENGTH:
        raise ValueError("Username must be at least 2 characters.")

    if len(username) > MAX_USERNAME_LENGTH:
        raise ValueError("Username must be 24 characters or fewer.")

    if not USERNAME_PATTERN.fullmatch(username):
        raise ValueError("Use letters, numbers, spaces, hyphens, or underscores.")

    return username


def validate_message(raw_message: str) -> str:
    message = (raw_message or "").strip()

    if not message:
        raise ValueError("Message cannot be empty.")

    if len(message) > MAX_MESSAGE_LENGTH:
        raise ValueError("Message must be 500 characters or fewer.")

    return message
