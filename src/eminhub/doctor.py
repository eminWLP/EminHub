"""Non-destructive local environment diagnostics."""
import platform
import sys
from pathlib import Path
from .ollama import installed_model_name


def format_report(report, translate=lambda text: text):
    lines = []
    for item in report["checks"]:
        detail = item["detail"]
        if isinstance(detail, list):
            detail = ", ".join(detail) or "—"
        lines.append(("[OK] " if item["ok"] else "[!] ") + translate(item["name"]) + " · " + translate(str(detail)))
    if report["next_steps"]:
        lines.extend(["", translate("Next steps"), *(translate(step) for step in report["next_steps"])])
    return "\n".join(lines)


def diagnose(provider, root=None, index_database=None, chat_model=None, embedding_model=None, desktop=False):
    checks = [
        {"name": "python", "ok": sys.version_info >= (3, 11),
         "detail": platform.python_version()},
    ]
    try:
        import tkinter as tk
        interpreter = tk.Tcl()
        checks.append({"name": "tkinter", "ok": True, "detail": "Tcl " + interpreter.eval("info patchlevel")})
    except Exception as exc:
        checks.append({"name": "tkinter", "ok": False, "detail": str(exc)})
    if desktop:
        try:
            import tkinter as tk
            window = tk.Tk()
            try:
                window.withdraw()
                window.update_idletasks()
            finally:
                window.destroy()
            checks.append({"name": "desktop", "ok": True, "detail": "Tk window created"})
        except Exception as exc:
            checks.append({"name": "desktop", "ok": False, "detail": str(exc)})
    models = []
    reachable = False
    try:
        models = provider.models()
        reachable = True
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
    for name, model in (("chat_inference", chat_model), ("embedding_inference", embedding_model)):
        if not model:
            continue
        if not reachable or installed_model_name(model, models) is None:
            checks.append({"name": name, "ok": False, "detail": "Model is not available"})
            continue
        try:
            if name == "chat_inference":
                result = provider.chat(model, [{"role": "user", "content": "Reply with the word ready."}])
                valid = isinstance(result, str) and bool(result.strip())
            else:
                result = provider.embed(model, ["EminHub diagnostic"])
                valid = isinstance(result, list) and len(result) == 1 and bool(result[0])
            checks.append({"name": name, "ok": valid, "detail": "Inference completed" if valid else "Empty response"})
        except (OSError, RuntimeError, ValueError) as exc:
            checks.append({"name": name, "ok": False, "detail": str(exc)})
    guidance = {
        "python": "Install Python 3.11 or newer.",
        "tkinter": "Install a Python distribution with Tkinter support.",
        "desktop": "Run EminHub in a Windows desktop session with Tk support.",
        "ollama": "Start Ollama locally, then run ollama list.",
        "models": "Download a local model with ollama pull MODEL_NAME.",
        "workspace": "Select an existing directory with --root.",
        "index": "Build the index with eminhub index build before querying it.",
        "chat_inference": "Check the chat model name and Ollama logs, then retry.",
        "embedding_inference": "Check the embedding model name and Ollama logs, then retry.",
    }
    return {"ok": all(item["ok"] for item in checks), "checks": checks,
            "next_steps": [guidance[item["name"]] for item in checks if not item["ok"]
                           and (reachable or item["name"] != "models")]}


def private_preview(report):
    """Return only fixed diagnostic fields suitable for manual review and sharing."""
    allowed = {"python", "tkinter", "desktop", "ollama", "models", "workspace",
               "index", "chat_inference", "embedding_inference"}
    return {"format": 1, "checks": [
        {"name": item["name"], "ok": bool(item["ok"])}
        for item in report.get("checks", []) if item.get("name") in allowed
    ]}
