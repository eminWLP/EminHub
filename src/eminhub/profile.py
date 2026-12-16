"""Explicit local startup profiles for chat and desktop sessions."""
import json
from pathlib import Path

FIELDS = {"model", "memory_db", "route_config", "index_db", "embedding_model",
          "auto_memory", "searx_url", "session", "root", "stream", "language"}


def load_profile(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Profile exceeds 64 KiB")
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) - FIELDS:
        raise ValueError("Unknown profile settings")
    for key, value in data.items():
        if key in ("auto_memory", "stream"):
            if type(value) is not bool:
                raise ValueError(key + " must be a boolean")
        elif not isinstance(value, str) or not value.strip() or len(value) > 4096:
            raise ValueError("Invalid profile setting: " + key)
    if "language" in data and data["language"] not in ("en", "tr"):
        raise ValueError("Unsupported language")
    return data


def apply_profile(args):
    path = getattr(args, "profile", None)
    if not path:
        return
    for key, value in load_profile(path).items():
        if hasattr(args, key) and getattr(args, key) in (None, False):
            setattr(args, key, value)
