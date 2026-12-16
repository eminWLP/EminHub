"""Bounded text search in a user-selected workspace."""
from pathlib import Path
from .workspace import Workspace, LIMIT

EXTENSIONS = {".md", ".txt", ".py", ".json", ".toml", ".yaml", ".yml"}
EXCLUDED = {".git", ".venv", "venv", "node_modules", "__pycache__", ".obsidian"}

def search(workspace: Workspace, query: str, limit: int = 20):
    if not query.strip():
        raise ValueError("Search query is empty")
    limit = max(1, min(int(limit), 100))
    results = []
    visited = 0
    for path in workspace.root.rglob("*"):
        rel = path.relative_to(workspace.root)
        if any(part.lower() in EXCLUDED or part.startswith(".") for part in rel.parts):
            continue
        if not path.is_file() or path.suffix.lower() not in EXTENSIONS:
            continue
        visited += 1
        if visited > 10000:
            break
        try:
            content = workspace.read(str(rel))
        except (OSError, ValueError, UnicodeError):
            continue
        for number, line in enumerate(content.splitlines(), 1):
            if query.casefold() in line.casefold():
                results.append({"path": str(rel), "line": number, "text": line[:500]})
                if len(results) >= limit:
                    return results
    return results
