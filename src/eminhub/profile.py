"""Explicit local startup profiles for chat and desktop sessions."""
import json
import os
from pathlib import Path
import tempfile

FIELDS = {"model", "memory_db", "route_config", "index_db", "embedding_model",
          "auto_memory", "searx_url", "session", "root", "stream", "language"}


def default_profile():
    """Return the per-user startup profile location without creating files."""
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / "EminHub" / "profile.json"


def configure_profile(path, model, models, *, language="tr", notes=False, session=False, overwrite=False):
    if not model:
        if len(models) != 1:
            raise ValueError("Select an installed model with --model")
        model = models[0]
    from .ollama import installed_model_name
    selected = installed_model_name(model, models)
    if selected is None:
        raise ValueError("Model is not installed in Ollama: " + model)
    path = Path(path).expanduser().resolve()
    settings = {"model": selected, "language": language, "stream": True}
    if notes:
        settings["memory_db"] = str(path.parent / "notes.sqlite3")
    if session:
        settings["session"] = str(path.parent / "chat.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    save_profile(path, settings, overwrite=overwrite)
    return path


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


def save_profile(path, settings, *, overwrite=True):
    """Write a validated profile atomically to the selected destination."""
    if not isinstance(settings, dict) or set(settings) - FIELDS:
        raise ValueError("Unknown profile settings")
    for key, value in settings.items():
        if key in ("auto_memory", "stream"):
            if type(value) is not bool:
                raise ValueError(key + " must be a boolean")
        elif not isinstance(value, str) or not value.strip() or len(value) > 4096:
            raise ValueError("Invalid profile setting: " + key)
    if "language" in settings and settings["language"] not in ("en", "tr"):
        raise ValueError("Unsupported language")
    raw = json.dumps(settings, ensure_ascii=False, indent=2).encode("utf-8")
    if len(raw) > 65536:
        raise ValueError("Profile exceeds 64 KiB")
    destination = Path(path)
    fd, temporary = tempfile.mkstemp(dir=destination.parent, prefix=".eminhub-profile-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if overwrite:
            os.replace(temporary, destination)
        elif os.name == "nt":
            # Windows rename fails if the destination already exists.
            os.rename(temporary, destination)
        else:
            os.link(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
