"""Offline workspace performance probe using synthetic data only."""
import argparse
import json
from pathlib import Path
import tempfile
import time
import tracemalloc

from eminhub.knowledge import list_files, ranked_search, search
from eminhub.workspace import Workspace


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
                first = time.perf_counter() - start
                repeat_start = time.perf_counter()
                operation()
                repeat = time.perf_counter() - repeat_start
                _, peak = tracemalloc.get_traced_memory()
                results[name] = {"seconds": round(first, 4), "repeat_seconds": round(repeat, 4),
                                 "results": len(rows), "peak_bytes_since_start": peak}
        finally:
            tracemalloc.stop()
        return {"files": count, "operations": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--files", type=int, default=1000)
    print(json.dumps(run(parser.parse_args().files), indent=2))
