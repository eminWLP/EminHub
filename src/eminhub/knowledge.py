"""Bounded text search in a user-selected workspace."""
import os
import re
from pathlib import Path
from .retrieval import tokens, rank_notes, fold_text
from .workspace import Workspace, LIMIT

EXTENSIONS = {
    ".md", ".txt", ".py", ".json", ".toml", ".yaml", ".yml",
    ".cs", ".rs", ".js", ".ts", ".tsx", ".jsx", ".html", ".css",
    ".c", ".h", ".cpp", ".hpp", ".go", ".java", ".sql", ".ps1",
}
EXCLUDED = {".git", ".venv", "venv", "node_modules", "__pycache__", ".obsidian",
            "dist", "target", "build", "memory", "hafiza"}

def shared_path(workspace, relative):
    """Allow automatic retrieval only from public workspace paths."""
    path = workspace.path(relative)
    parts = tuple(part.casefold() for part in path.relative_to(workspace.root).parts)
    if (any(part.startswith(".") or part in EXCLUDED or part == "private" for part in parts)
            or any(part.startswith("id_") or "~" in part for part in parts)
            or (len(parts) > 1 and parts[0] == "assets" and parts[1] in ("raw", "files"))
            or (parts[0] == "workspaces" and len(parts) > 1 and parts != ("workspaces", "readme.md"))):
        raise ValueError("Private path is unavailable to automatic retrieval")
    return path

def list_files(workspace, limit=100):
    """List eligible workspace files without reading their contents."""
    return scan_files(workspace, limit)[0]


def scan_files(workspace, limit=100):
    """Return eligible files and whether a limit or traversal error interrupted enumeration."""
    limit = max(1, min(int(limit), 1000))
    results = []
    visited = 0
    incomplete = False

    def mark_incomplete(error):
        nonlocal incomplete
        incomplete = True

    for directory, dirs, files in os.walk(workspace.root, followlinks=False, onerror=mark_incomplete):
        base = Path(directory)
        dirs[:] = sorted(name for name in dirs if not name.startswith(".")
                         and name.lower() not in EXCLUDED and _allowed(workspace, base / name))
        for name in sorted(files):
            visited += 1
            if visited > 10000:
                return results, True
            path = base / name
            if name.startswith(".") or path.suffix.lower() not in EXTENSIONS or not _allowed(workspace, path):
                continue
            try:
                if not path.is_file() or path.stat().st_nlink != 1:
                    continue
                results.append({"path": str(path.relative_to(workspace.root)), "bytes": path.stat().st_size})
            except OSError:
                incomplete = True
                continue
            if len(results) >= limit:
                return results, True
    return results, incomplete

def _excerpt(line, offset, width=500):
    """Map a folded match back to original text, including casefold expansions."""
    if len(line) <= width:
        return line
    if not line.isascii():
        low, high = 0, len(line)
        while low < high:
            middle = (low + high) // 2
            if len(fold_text(line[:middle + 1])) <= offset:
                low = middle + 1
            else:
                high = middle
        offset = low
    start = min(max(0, offset - width // 4), len(line) - width)
    return line[start:start + width]


def _first_term(line, terms):
    return next((match.start() for match in re.finditer(r"[^\W_]+", fold_text(line))
                 if match.group() in terms), None)


def _allowed(workspace, path):
    try:
        shared_path(workspace, str(path.relative_to(workspace.root)))
        return True
    except (OSError, ValueError):
        return False



SEARCH_BYTES = 64 * 1024 * 1024
SEARCH_ENTRIES = 10000
SEARCH_MATCHES = 10000


def _texts(workspace, status):
    def skipped(error):
        status["skipped"] += 1

    visited = 0
    for directory, dirs, files in os.walk(workspace.root, followlinks=False, onerror=skipped):
        base = Path(directory)
        dirs[:] = sorted(name for name in dirs if not name.startswith(".")
                         and name.lower() not in EXCLUDED and _allowed(workspace, base / name))
        for name in sorted(files):
            visited += 1
            if visited > SEARCH_ENTRIES:
                status["limits"].append("entries")
                return
            path = base / name
            if name.startswith(".") or path.suffix.lower() not in EXTENSIONS:
                continue
            relative = str(path.relative_to(workspace.root))
            try:
                shared_path(workspace, relative)
            except ValueError:
                continue  # Policy exclusions do not count as unreadable documents.
            except OSError as error:
                skipped(error)
                continue
            try:
                size = path.stat().st_size
                if size > LIMIT:
                    status["skipped"] += 1
                    continue
                if status["bytes"] + size > SEARCH_BYTES:
                    status["limits"].append("bytes")
                    return
                raw = workspace.read_bytes(relative)
                if raw is None:
                    status["skipped"] += 1
                    continue
                if status["bytes"] + len(raw) > SEARCH_BYTES:
                    status["limits"].append("bytes")
                    return
                status["bytes"] += len(raw)
                content = raw.decode("utf-8")
            except (OSError, ValueError) as error:
                skipped(error)
                continue
            status["scanned"] += 1
            yield relative, content


def search_status(workspace, query, limit=20, *, ranked=False, distinct_paths=False):
    """Return rows and coverage without exposing skipped paths or file contents."""
    if not isinstance(query, str) or not query.strip() or len(query) > 4096:
        raise ValueError("Query must contain 1 to 4096 characters")
    limit = max(1, min(int(limit), 20 if ranked else 100))
    status = dict(rows=[], scanned=0, skipped=0, bytes=0, limits=[], limited=False)
    needle = set(tokens(query)) if ranked else fold_text(query)
    if not needle:
        return status
    candidates = []
    for relative, content in _texts(workspace, status):
        for number, line in enumerate(content.splitlines(), 1):
            if ranked:
                offset = _first_term(line, needle)
                if offset is None:
                    continue
                candidates.append({"id": len(candidates) + 1, "content": line, "offset": offset,
                                   "path": relative, "line": number})
                if len(candidates) >= SEARCH_MATCHES:
                    status["limits"].append("candidates")
                    break
            else:
                offset = fold_text(line).find(needle)
                if offset < 0:
                    continue
                status["rows"].append(dict(path=relative, line=number, text=_excerpt(line, offset)))
                if len(status["rows"]) >= limit:
                    status["limits"].append("results")
                    break
        if status["limits"]:
            break
    if ranked:
        count = len({r["path"] for r in candidates}) if distinct_paths else len(candidates)
        if count > limit:
            status["limits"].append("results")
        rows = rank_notes(query, candidates, limit, distinct_paths=distinct_paths)
        status["rows"] = [{"path": row["path"], "line": row["line"],
                           "text": _excerpt(row["content"], row["offset"])}
                          for row in rows]
    status["limited"] = bool(status["limits"] or status["skipped"])
    return status


def ranked_search(workspace, query, limit=10, *, distinct_paths=False):
    return search_status(workspace, query, limit, ranked=True, distinct_paths=distinct_paths)["rows"]


def search(workspace: Workspace, query: str, limit: int = 20):
    return search_status(workspace, query, limit)["rows"]
