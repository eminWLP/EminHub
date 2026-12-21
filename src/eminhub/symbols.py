"""Bounded Python symbol lookup. Source code is parsed, never imported."""
import ast
from hashlib import sha256
from pathlib import Path

from .knowledge import scan_files, shared_path


def _parse(source):
    tree = ast.parse(source.decode("utf-8-sig"))
    entries = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            entries.append(("definition", node.name, node.lineno, ""))
        elif isinstance(node, (ast.ImportFrom, ast.Import)):
            prefix = "." * node.level + (node.module or "") if isinstance(node, ast.ImportFrom) else ""
            for item in node.names:
                entries.append(("import", item.name, node.lineno, prefix, item.asname or ""))
        elif isinstance(node, ast.Call):
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name:
                entries.append(("call", name, node.lineno, ""))
        if len(entries) >= 4096:
            return entries[:4096], True
    return entries, False


def lookup(workspace, symbol, limit=50):
    if not isinstance(symbol, str) or not symbol.isidentifier() or len(symbol) > 128:
        raise ValueError("Expected one Python identifier")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Limit must be 1 to 100")
    # Keep the previous scan available until the new scan has finished.
    # Eviction during a sequential walk can otherwise turn every lookup into a miss.
    previous = getattr(workspace, "_symbols", {})
    cache = {}
    entry_budget = 65536
    files, limited = scan_files(workspace, 1000)
    remaining = 16 * 1024 * 1024
    scanned = reused = skipped = 0
    hits = []
    for row in files:
        path = row["path"]
        if Path(path).suffix.lower() != ".py":
            continue
        if scanned + skipped >= 300 or remaining <= 0:
            limited = True
            break
        try:
            shared_path(workspace, path)
            source = workspace.read_bytes(path)
            if source is None:
                raise ValueError("Missing source")
            remaining -= len(source)
            if remaining < 0:
                limited = True
                break
            key = sha256(source).digest()
            parsed = cache.get(key) or previous.get(key)
            if parsed is not None:
                reused += 1
            else:
                parsed = _parse(source)
            entries, truncated = parsed
            if key not in cache and len(entries) <= entry_budget:
                cache[key] = parsed
                entry_budget -= len(entries)
        except (OSError, ValueError, SyntaxError, RecursionError, OverflowError):
            skipped += 1
            continue
        scanned += 1
        limited |= truncated
        aliases = {e[4] for e in entries if e[0] == "import" and e[1] == symbol and e[4]}
        test = Path(path).name.startswith("test_") or Path(path).name.endswith("_test.py")
        for kind, name, line, module, *alias in entries:
            if name != symbol and not (kind == "call" and name in aliases):
                continue
            hits.append({"kind": kind, "path": path, "line": line, "name": name,
                         "module": module, "test": test})
            if len(hits) >= 2000:
                limited = True
                break
        if len(hits) >= 2000:
            break
    workspace._symbols = cache
    hits.sort(key=lambda h: (h["kind"] != "definition", not h["test"], h["path"], h["line"]))
    return {"rows": hits[:limit], "limited": limited or len(hits) > limit or bool(skipped),
            "scanned": scanned, "skipped": skipped, "reused": reused}
