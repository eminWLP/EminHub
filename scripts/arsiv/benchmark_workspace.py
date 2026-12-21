"""Offline workspace performance probe using synthetic data only."""
import argparse
import json
from pathlib import Path
import tempfile
import time
import tracemalloc

from eminhub.knowledge import list_files, ranked_search, search
from eminhub.retrieval import rank_notes
from eminhub.workspace import Workspace


def measure_ranking(count=1500):
    """Measure only BM25 allocations after preparing the synthetic corpus."""
    if type(count) is not int or not 5 <= count <= 10000:
        raise ValueError("Use 5 to 10000 ranking documents")
    if tracemalloc.is_tracing():
        raise RuntimeError("Run ranking measurement outside an active memory trace")
    content = "aranan " + " ".join(f"kelime{n:04d}" for n in range(160))
    notes = [dict(id=i, content=content) for i in range(count)]
    tracemalloc.start()
    try:
        start = time.perf_counter()
        rows = rank_notes("aranan", notes, 5)
        elapsed = time.perf_counter() - start
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    ids = [row["id"] for row in rows]
    if ids != list(range(count - 1, count - 6, -1)):
        raise ValueError("Unexpected ranking order for tied documents")
    return {"documents": count, "words_per_document": 161, "top_ids": ids,
            "peak_python_bytes": peak, "seconds": round(elapsed, 4)}


def run(count):
    if not 1 <= count <= 10000:
        raise ValueError("File count must be between 1 and 10000")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for i in range(count):
            (root / f"file_{i:05}.md").write_text(
                f"# Document {i}\nLocal search sample group {i % 10}\n", encoding="utf-8")
        workspace = Workspace(root)
        results = {}
        tracemalloc.start()
        try:
            for name, operation in (
                ("list", lambda: list_files(workspace, 100)),
                ("search", lambda: search(workspace, "group 7", 20)),
                ("ranked", lambda: ranked_search(workspace, "sample group 7", 20)),
            ):
                start = time.perf_counter()
                rows = operation()
                _, peak = tracemalloc.get_traced_memory()
                results[name] = {"seconds": round(time.perf_counter() - start, 4),
                                 "results": len(rows), "peak_bytes_since_start": peak}
        finally:
            tracemalloc.stop()
        return {"files": count, "operations": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--files", type=int, default=1000)
    mode.add_argument("--ranking", type=int, metavar="DOCUMENTS",
                      help="Measure in-memory ranking only (5 to 10000 documents)")
    args = parser.parse_args()
    result = measure_ranking(args.ranking) if args.ranking is not None else run(args.files)
    print(json.dumps(result, indent=2))
