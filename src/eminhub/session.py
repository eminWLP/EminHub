"""Explicit local conversation export and import."""
import json
from pathlib import Path

MAX_BYTES = 4 * 1024 * 1024

def save_session(path, chat):
    data = json.dumps({"version": 1, "model": chat.model, "messages": chat.messages},
                      ensure_ascii=False, indent=2).encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("Session exceeds size limit")
    Path(path).write_bytes(data)

def load_session(path, provider):
    from .chat import Chat
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Session exceeds size limit")
    payload = json.loads(data)
    if not isinstance(payload, dict) or payload.get("version") != 1:
        raise ValueError("Unsupported session format")
    model = payload.get("model")
    messages = payload.get("messages")
    if not isinstance(model, str) or not model or not isinstance(messages, list):
        raise ValueError("Invalid session")
    for message in messages:
        if (not isinstance(message, dict) or message.get("role") not in ("user", "assistant")
                or not isinstance(message.get("content"), str)):
            raise ValueError("Invalid session message")
    chat = Chat(model, provider)
    chat.messages = [{"role": m["role"], "content": m["content"]} for m in messages]
    return chat
