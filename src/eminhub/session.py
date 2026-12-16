"""Explicit local conversation export and import."""
import json
import hashlib
from contextlib import contextmanager
import os
from pathlib import Path
import tempfile
import stat

MAX_BYTES = 4 * 1024 * 1024


@contextmanager
def session_lock(path):
    """Coordinate autosaves from cooperating EminHub processes."""
    from .workspace import opened_path
    lock_path = Path(str(Path(path).resolve()) + ".lock")
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(lock_path, flags, 0o600), "r+b") as stream:
        info = os.fstat(stream.fileno())
        actual = opened_path(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or getattr(info, "st_nlink", 1) > 1
                or (actual is not None and actual != lock_path)
                or not os.path.samestat(info, lock_path.lstat())):
            raise ValueError("Invalid session lock file")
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

    def load(self, provider):
        """Load the same bytes used to establish the autosave fingerprint."""
        with session_lock(self.path):
            try:
                with self.path.open("rb") as stream:
                    data = stream.read(MAX_BYTES + 1)
            except FileNotFoundError:
                self.fingerprint = None
                return None
            chat = decode_session(data, provider)
            self.fingerprint = hashlib.sha256(data).digest()
            return chat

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
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    return decode_session(data, provider)


def decode_session(data, provider):
    from .chat import Chat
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


def find_sessions(directory, query, limit=20):
    """Search explicitly selected, non-recursive session files."""
    from .retrieval import fold_text
    from .workspace import opened_path
    if not isinstance(query, str) or not 0 < len(query.strip()) <= 512:
        raise ValueError("Query must contain 1 to 512 characters")
    root = Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Select a session directory")
    candidates = []
    scanned = 0
    truncated = False
    for visited, path in enumerate(root.iterdir(), 1):
        if visited > 1000:
            truncated = True
            break
        if path.suffix.lower() != ".json":
            continue
        scanned += 1
        if scanned > 200:
            truncated = True
            break
        try:
            info = path.lstat()
            if (not stat.S_ISREG(info.st_mode) or getattr(info, "st_nlink", 1) > 1
                    or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
                    or info.st_size > MAX_BYTES):
                continue
            candidates.append((info.st_mtime_ns, path, info.st_size))
        except OSError:
            continue
    results = []
    budget = 32 * 1024 * 1024
    needle = fold_text(query.strip())
    for _, path, size in sorted(candidates, key=lambda row: (-row[0], str(row[1]))):
        if size > budget:
            truncated = True
            continue
        try:
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
            with os.fdopen(os.open(path, flags), "rb") as stream:
                opened = os.fstat(stream.fileno())
                actual = opened_path(stream.fileno())
                current = path.lstat()
                if (not stat.S_ISREG(opened.st_mode) or getattr(opened, "st_nlink", 1) > 1
                        or not os.path.samestat(opened, current)
                        or (actual is not None and actual != path)):
                    continue
                raw = stream.read(min(MAX_BYTES + 1, budget + 1))
                if len(raw) > budget:
                    truncated = True
                    continue
                budget -= len(raw)
                chat = decode_session(raw, None)
        except (OSError, ValueError, UnicodeError):
            continue
        for message in chat.messages:
            position = fold_text(message["content"]).find(needle)
            if position >= 0:
                start = max(0, position - 100)
                results.append({"path": str(path), "model": chat.model, "role": message["role"],
                                "excerpt": message["content"][start:start + 300]})
                break
        if len(results) >= max(1, min(int(limit), 50)):
            truncated = True
            break
    return {"results": results, "truncated": truncated}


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
