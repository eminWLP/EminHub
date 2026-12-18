"""Bounded text search in a user-selected workspace."""
import os
import re
import stat
from dataclasses import asdict, dataclass
from pathlib import Path
from .retrieval import tokens, rank_notes, fold_text
from .workspace import Workspace, LIMIT

EXTENSIONS = {
    ".md", ".txt", ".py", ".json", ".toml", ".yaml", ".yml",
    ".cs", ".rs", ".js", ".ts", ".tsx", ".jsx", ".html", ".css",
    ".c", ".h", ".cpp", ".hpp", ".go", ".java", ".sql", ".ps1",
}
EXCLUDED = {".git", ".venv", "venv", "node_modules", "__pycache__", ".obsidian",
            "memory", "hafiza", "dist", "target", "build"}
SENSITIVE_NAME = re.compile(
    r"^(?:credentials?|secrets?|passwords?|api[-_]?keys?|access[-_]?tokens?|private[-_]?keys?)(?:[._-]|$)",
    re.IGNORECASE,
)
SCAN_MAX_ENTRIES = 10000
SCAN_MAX_BYTES = 64 * LIMIT


@dataclass
class ScanStats:
    files_scanned: int = 0
    unreadable: int = 0
    invalid_text: int = 0
    rejected: int = 0
    bytes_scanned: int = 0
    limited: bool = False


def _scan_text(workspace, stats):
    """Walk once per search, with bounded work and path-free diagnostics."""
    def on_error(_error):
        stats.unreadable += 1

    entries = 0
    for directory, dirs, files in os.walk(workspace.root, followlinks=False, onerror=on_error):
        remaining = SCAN_MAX_ENTRIES - entries
        count = len(dirs) + len(files)
        entries += count
        base = Path(directory)
        if count > remaining:
            # Keep the reachable prefix instead of dropping the entire directory.
            stats.limited = True
            dirs.clear()
        else:
            dirs[:] = sorted(name for name in dirs if not name.startswith(".")
                             and name.lower() not in EXCLUDED and _allowed(workspace, base / name))
        for name in sorted(files)[:remaining]:
            path = base / name
            if name.startswith(".") or path.suffix.lower() not in EXTENSIONS:
                continue
            relative = str(path.relative_to(workspace.root))
            try:
                shared_path(workspace, relative)
            except OSError:
                stats.unreadable += 1
                continue
            except ValueError:
                continue  # Protected paths do not contribute to diagnostics.
            try:
                data = workspace.read_bytes(relative)
                if data is None:
                    stats.unreadable += 1
                    continue
                if stats.bytes_scanned + len(data) > SCAN_MAX_BYTES:
                    stats.limited = True
                    return
                stats.bytes_scanned += len(data)
                if b"\0" in data:
                    stats.invalid_text += 1
                    continue
                content = data.decode("utf-8-sig")
            except UnicodeError:
                stats.invalid_text += 1
                continue
            except OSError:
                stats.unreadable += 1
                continue
            except ValueError:
                stats.rejected += 1
                continue
            stats.files_scanned += 1
            yield relative, content
        if count > remaining:
            return

def shared_path(workspace, relative):
    """Allow automatic retrieval only from public workspace paths."""
    path = workspace.path(relative)
    parts = tuple(part.casefold() for part in path.relative_to(workspace.root).parts)
    if (any(part.startswith(".") or part in EXCLUDED or part == "private" or SENSITIVE_NAME.match(part)
            for part in parts)
            or (len(parts) > 1 and parts[0] == "assets" and parts[1] in ("raw", "files"))
            or (parts[0] == "workspaces" and len(parts) > 1 and parts != ("workspaces", "readme.md"))):
        raise ValueError("Private path is unavailable to automatic retrieval")
    return path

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
                info = path.stat(follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    continue
                results.append({"path": str(path.relative_to(workspace.root)), "bytes": info.st_size})
            except OSError:
                continue
            if len(results) >= limit:
                return results
    return results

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


def ranked_search(workspace, query, limit=10, *, distinct_paths=False, stats=None):
    """Rank matching lines across eligible workspace files."""
    if not isinstance(query, str) or not query.strip() or len(query) > 4096:
        raise ValueError("Query must contain 1 to 4096 characters")
    terms = set(tokens(query))
    if not terms:
        return []
    candidates = []
    stats = stats if stats is not None else ScanStats()
    for relative, content in _scan_text(workspace, stats):
        for number, line in enumerate(content.splitlines(), 1):
            offset = _first_term(line, terms)
            if offset is not None:
                candidates.append({"id": len(candidates) + 1, "content": _excerpt(line, offset, 2000),
                                   "path": relative, "line": number})
                if len(candidates) >= 10000:
                    stats.limited = True
                    break
        if len(candidates) >= 10000:
            break
    return [{"path": row["path"], "line": row["line"],
             "text": _excerpt(row["content"], _first_term(row["content"], terms) or 0)}
            for row in rank_notes(query, candidates, min(limit, 20), distinct_paths=distinct_paths)]


def _allowed(workspace, path):
    try:
        shared_path(workspace, str(path.relative_to(workspace.root)))
        return True
    except (OSError, ValueError):
        return False

def search(workspace: Workspace, query: str, limit: int = 20, *, stats=None):
    if not isinstance(query, str) or not query.strip() or len(query) > 4096:
        raise ValueError("Query must contain 1 to 4096 characters")
    needle = fold_text(query)
    if not needle:
        return []
    limit = max(1, min(int(limit), 100))
    results = []
    stats = stats if stats is not None else ScanStats()
    for relative, content in _scan_text(workspace, stats):
        for number, line in enumerate(content.splitlines(), 1):
            offset = fold_text(line).find(needle)
            if offset >= 0:
                results.append({"path": relative, "line": number, "text": _excerpt(line, offset)})
                if len(results) >= limit:
                    stats.limited = True
                    return results
    return results


def search_with_report(workspace, query, limit=20, *, ranked=False):
    """Return matches and aggregate scan diagnostics without private paths."""
    stats = ScanStats()
    operation = ranked_search if ranked else search
    matches = operation(workspace, query, limit, stats=stats)
    return {"matches": matches, "scan": asdict(stats)}
