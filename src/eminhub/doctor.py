"""Non-destructive local environment diagnostics."""
import importlib.util
import platform
import sys
from pathlib import Path


def diagnose(provider, root=None, index_database=None):
    checks = [
        {"name": "python", "ok": sys.version_info >= (3, 11),
         "detail": platform.python_version()},
        {"name": "tkinter", "ok": importlib.util.find_spec("tkinter") is not None,
         "detail": "Desktop interface availability"},
    ]
    try:
        models = provider.models()
        checks.append({"name": "ollama", "ok": True, "detail": "Local server is reachable"})
        checks.append({"name": "models", "ok": bool(models), "detail": models})
    except (OSError, RuntimeError, ValueError) as exc:
        checks.append({"name": "ollama", "ok": False, "detail": str(exc)})
        checks.append({"name": "models", "ok": False, "detail": []})
    if root is not None:
        from .workspace import Workspace
        try:
            workspace = Workspace(root)
            checks.append({"name": "workspace", "ok": True, "detail": str(workspace.root)})
        except (OSError, ValueError) as exc:
            checks.append({"name": "workspace", "ok": False, "detail": str(exc)})
    if index_database is not None:
        path = Path(index_database).expanduser()
        checks.append({"name": "index", "ok": path.is_file(), "detail": str(path)})
    guidance = {
        "python": "Install Python 3.11 or newer.",
        "tkinter": "Install a Python distribution with Tkinter support.",
        "ollama": "Start Ollama locally, then run ollama list.",
        "models": "Download a local model with ollama pull MODEL_NAME.",
        "workspace": "Select an existing directory with --root.",
        "index": "Build the index with eminhub index build before querying it.",
    }
    return {"ok": all(item["ok"] for item in checks), "checks": checks,
            "next_steps": [guidance[item["name"]] for item in checks if not item["ok"]]}
