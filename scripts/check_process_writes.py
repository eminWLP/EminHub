"""Race independent Windows processes against the same reviewed file."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from eminhub.workspace import Workspace


def wait_for(paths):
    deadline = time.monotonic() + 15
    while not all(path.exists() for path in paths):
        if time.monotonic() >= deadline:
            raise TimeoutError("Writer synchronization failed")
        time.sleep(.01)


def worker(root, number):
    ws = Workspace(root)
    proposal = ws.propose("shared.txt", str(number))
    (root / f"ready-{number}").touch()
    wait_for([root / "start"])
    try:
        ws.apply(proposal, approved=True)
    except ValueError as exc:
        if "changed since review" not in str(exc):
            raise
        return 2
    return 0


def race():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        shared = root / "shared.txt"
        shared.write_text("original")
        children = []
        try:
            for i in range(4):
                children.append(subprocess.Popen([sys.executable, __file__, "--worker", str(i)],
                                                 env=dict(os.environ, EMINHUB_RACE_DIR=folder)))
            wait_for([root / f"ready-{i}" for i in range(4)])
            (root / "start").touch()
            codes = [child.wait(timeout=40) for child in children]
            if sorted(codes) != [0, 2, 2, 2] or shared.read_text() != str(codes.index(0)):
                raise RuntimeError(f"Unexpected writer results {codes}")
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill()
                child.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=int, choices=range(4))
    parser.add_argument("--rounds", type=int, default=10)
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Requires Windows process locks")
    if args.worker is not None:
        sys.exit(worker(Path(os.environ["EMINHUB_RACE_DIR"]), args.worker))
    for _ in range(args.rounds):
        race()
    print(json.dumps({"rounds": args.rounds, "writers": 4, "stale_rejections": args.rounds * 3}))
