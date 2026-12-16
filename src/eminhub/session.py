"""Explicit local conversation export and import."""
import json
import hashlib
from contextlib import contextmanager
import os
from pathlib import Path
import tempfile

MAX_BYTES = 4 * 1024 * 1024


@contextmanager
def session_lock(path):
    """Coordinate autosaves from cooperating EminHub processes."""
    lock_path = Path(str(path) + ".lock")
    with lock_path.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            if stream.seek(0, os.SEEK_END) == 0:
                stream.write(b"\0")
                stream.flush()
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise ValueError("Session is being saved by another process") from exc
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError("Session is being saved by another process") from exc
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


class SessionGuard:
    """Detect changes to an autosave file made by another application."""
    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
        self.fingerprint = self._fingerprint()

    def _fingerprint(self):
        try:
            with self.path.open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
        except FileNotFoundError:
            return None
        if len(data) > MAX_BYTES:
            raise ValueError("Session exceeds size limit")
        return hashlib.sha256(data).digest()

    def save(self, chat):
        with session_lock(self.path):
            if self._fingerprint() != self.fingerprint:
                raise ValueError("Saved session changed externally. Save the chat to another file.")
            save_session(self.path, chat)
            self.fingerprint = self._fingerprint()

def validate_session(model, messages):
    if (not isinstance(model, str) or not model.strip() or len(model) > 256
            or not isinstance(messages, list) or len(messages) > 10000):
        raise ValueError("Invalid session")
    for message in messages:
        if (not isinstance(message, dict) or message.get("role") not in ("user", "assistant")
                or not isinstance(message.get("content"), str)
                or set(message) != {"role", "content"}):
            raise ValueError("Invalid session message")


def save_session(path, chat):
    validate_session(chat.model, chat.messages)
    data = json.dumps({"version": 1, "model": chat.model, "messages": chat.messages},
                      ensure_ascii=False, indent=2).encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("Session exceeds size limit")
    destination = Path(path)
    fd, temporary = tempfile.mkstemp(dir=destination.parent, prefix=".eminhub-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def load_session(path, provider):
    from .chat import Chat
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Session exceeds size limit")
    payload = json.loads(data)
    if (not isinstance(payload, dict) or type(payload.get("version")) is not int
            or payload["version"] != 1):
        raise ValueError("Unsupported session format")
    model = payload.get("model")
    messages = payload.get("messages")
    validate_session(model, messages)
    chat = Chat(model, provider)
    chat.messages = [{"role": m["role"], "content": m["content"]} for m in messages]
    return chat


def export_markdown(source, destination):
    """Export a validated session to a new Markdown file."""
    chat = load_session(source, None)
    export_chat_markdown(chat, destination)


def export_chat_markdown(chat, destination):
    validate_session(chat.model, chat.messages)
    content = ["# EminHub conversation", "", "Model: " + chat.model, ""]
    for message in chat.messages:
        content.extend(["## " + message["role"].title(), "", message["content"], ""])
    # Exclusive creation avoids overwriting an existing document or the session.
    with Path(destination).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(content))
