"""Exercise reviewed writes and stale proposals in a disposable workspace."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import time

from eminhub.workspace import Workspace


def run(seconds, workers):
    if not 1 <= seconds <= 7200 or not 1 <= workers <= 8:
        raise ValueError("Use 1-7200 seconds and 1-8 workers")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        workspace = Workspace(root)
        deadline = time.monotonic() + seconds

        def exercise(worker):
            name = f"worker_{worker}.txt"
            (root / name).write_text("initial", encoding="utf-8")
            count = 0
            while time.monotonic() < deadline:
                proposal = workspace.propose(name, f"value {count}")
                workspace.apply(proposal, approved=True)
                stale = workspace.propose(name, "stale")
                (root / name).write_text(f"external {count}", encoding="utf-8")
                try:
                    workspace.apply(stale, approved=True)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Stale proposal was accepted")
                if workspace.read(name) != f"external {count}":
                    raise AssertionError("External change was overwritten")
                count += 1
            return count

        start = time.monotonic()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            counts = list(pool.map(exercise, range(workers)))
        return {"ok": True, "seconds": round(time.monotonic() - start, 2),
                "workers": workers, "iterations": counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    print(json.dumps(run(args.seconds, args.workers), indent=2))
