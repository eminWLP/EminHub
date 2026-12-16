"""Bounded text search in a user-selected workspace."""
import os
from pathlib import Path
from .retrieval import tokens, rank_notes, fold_text
from .workspace import Workspace, LIMIT

EXTENSIONS = {
    ".md", ".txt", ".py", ".json", ".toml", ".yaml", ".yml",
    ".cs", ".rs", ".js", ".ts", ".tsx", ".jsx", ".html", ".css",
    ".c", ".h", ".cpp", ".hpp", ".go", ".java", ".sql", ".ps1",
}
EXCLUDED = {".git", ".venv", "venv", "node_modules", "__pycache__", ".obsidian"}

def list_files(workspace, limit=100):
    """List eligible workspace files without reading their contents."""
    limit = max(1, min(int(limit), 1000))
    results = []
    visited = 0
    for directory, dirs, files in os.walk(workspace.root, followlinks=False):
        base = Path(directory)
        dirs[:] = sorted(name for name in dirs if not name.startswith(".")
                         and name.lower() not in EXCLUDED and _allowed(workspace, base / name))
        for name in sorted(files):
            visited += 1
            if visited > 10000:
                return results
            path = base / name
            if name.startswith(".") or path.suffix.lower() not in EXTENSIONS or not _allowed(workspace, path):
                continue
            try:
                if not path.is_file():
                    continue
                results.append({"path": str(path.relative_to(workspace.root)), "bytes": path.stat().st_size})
            except OSError:
                continue
            if len(results) >= limit:
                return results
    return results

def ranked_search(workspace, query, limit=10, *, distinct_paths=False):
    """Rank matching lines across eligible workspace files."""
    if not isinstance(query, str) or not query.strip() or len(query) > 4096:
        raise ValueError("Query must contain 1 to 4096 characters")
    terms = set(tokens(query))
    candidates = []
    visited = 0
    for directory, dirs, files in os.walk(workspace.root, followlinks=False):
        base = Path(directory)
        dirs[:] = sorted(name for name in dirs if not name.startswith(".") and name.lower() not in EXCLUDED
                         and _allowed(workspace, base / name))
        for name in sorted(files):
            visited += 1
            if visited > 10000:
                break
            path = base / name
            if name.startswith(".") or path.suffix.lower() not in EXTENSIONS:
                continue
            relative = str(path.relative_to(workspace.root))
            try:
                content = workspace.read(relative)
            except (OSError, ValueError, UnicodeError):
                continue
            for number, line in enumerate(content.splitlines(), 1):
                if terms.intersection(tokens(line)):
                    candidates.append({"id": len(candidates) + 1, "content": line[:2000],
                                       "path": relative, "line": number})
                    if len(candidates) >= 10000:
                        break
            if len(candidates) >= 10000:
                break
        if len(candidates) >= 10000 or visited > 10000:
            break
    return [{"path": row["path"], "line": row["line"], "text": row["content"][:500]}
            for row in rank_notes(query, candidates, min(limit, 20), distinct_paths=distinct_paths)]


def _allowed(workspace, path):
    try:
        workspace.path(str(path.relative_to(workspace.root)))
        return True
    except (OSError, ValueError):
        return False

def search(workspace: Workspace, query: str, limit: int = 20):
    if not isinstance(query, str) or not query.strip() or len(query) > 4096:
        raise ValueError("Query must contain 1 to 4096 characters")
    needle = fold_text(query)
    limit = max(1, min(int(limit), 100))
    results = []
    visited = 0
    for directory, dirs, files in os.walk(workspace.root, followlinks=False):
        base = Path(directory)
        allowed = []
        for name in dirs:
            if name.lower() in EXCLUDED or name.startswith("."):
                continue
            try:
                workspace.path(str((base / name).relative_to(workspace.root)))
            except (OSError, ValueError):
                continue
            allowed.append(name)
        dirs[:] = allowed
        for name in files:
            visited += 1
            if visited > 10000:
                return results
            path = base / name
            rel = path.relative_to(workspace.root)
            if name.startswith(".") or path.suffix.lower() not in EXTENSIONS:
                continue
            try:
                content = workspace.read(str(rel))
            except (OSError, ValueError, UnicodeError):
                continue
            for number, line in enumerate(content.splitlines(), 1):
                if needle in fold_text(line):
                    results.append({"path": str(rel), "line": number, "text": line[:500]})
                    if len(results) >= limit:
                        return results
    return results
