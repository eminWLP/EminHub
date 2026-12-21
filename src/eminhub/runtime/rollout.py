"""One local writer per session directory. Store events, never executable instructions."""
import base64
import hashlib
import json
import re
import threading
import uuid
from ..workspace import Workspace

LIMIT = 65536
IMAGE = re.compile(r"data:image/[\w.+-]+;base64,([A-Za-z0-9+/=]+)", re.I)


def summary(match):
    try:
        raw = base64.b64decode(match[1], validate=True)
    except ValueError:
        return "[invalid image]"
    return f"[image bytes={len(raw)} sha256={hashlib.sha256(raw).hexdigest()}]"


def clean(value):
    if isinstance(value, str):
        return IMAGE.sub(summary, value)
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    return value


def record(event):
    def pack():
        return json.dumps(row, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode() + b"\n"
    if not isinstance(event, dict):
        raise ValueError("Expected an event object")
    row = clean(event)
    data = pack()
    if len(data) > LIMIT:
        text = row.get("output", "")
        row["output"] = "[TRUNCATED]"
        room = LIMIT - len(pack())
        if room < 0 or not isinstance(text, str):
            raise ValueError("Oversized event metadata")
        row["output"] = text[:room // 6] + "[TRUNCATED]"
        data = pack()
    return data


class Rollout:
    def __init__(self, directory):
        self.ws = Workspace(directory)
        self.lock = threading.RLock()

    def threads(self):
        return sorted(p.stem for p in self.ws.root.glob("*.jsonl")
                      if re.fullmatch("[a-f0-9]{32}", p.stem) and self.path(p.stem))

    def path(self, key):
        if not re.fullmatch("[a-f0-9]{32}", key):
            raise ValueError("Invalid thread id")
        path = self.ws.path(key + ".jsonl")
        if not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError("Invalid session file")
        return path

    def start(self):
        key = uuid.uuid4().hex
        self.ws.path(key + ".jsonl").touch(mode=0o600, exist_ok=False)
        return key

    def append(self, key, event):
        data = record(event)
        with self.lock, self.path(key).open("ab") as out:
            out.write(data)
            out.flush()

    def resume(self, key):
        rows = []
        with self.lock, self.path(key).open("rb") as stream:
            while line := stream.readline(LIMIT + 1):
                if len(line) > LIMIT or not line.endswith(b"\n"):
                    raise ValueError("Invalid session record")
                event = json.loads(line)
                if not isinstance(event, dict):
                    raise ValueError("Invalid session event")
                rows.append(event)
        return rows

    def fork(self, key, at_turn_id):
        rows = self.resume(key)
        end = max((i for i, row in enumerate(rows, 1) if row.get("turnId") == at_turn_id), default=0)
        if not end:
            raise ValueError("Unknown turn")
        branch = self.start()
        for row in rows[:end]:
            self.append(branch, row)
        return branch
