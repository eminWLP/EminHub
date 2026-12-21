"""Exercise reviewed writes and stale proposals in a disposable workspace."""
import argparse
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
import threading
import os
import time

from eminhub.workspace import Workspace


def contention(workspace, root, workers):
    """Exercise ordered and simultaneous competing proposals on one file."""
    if workers < 2:
        return {"ordered": "requires two workers", "simultaneous": "not run"}
    target = root / "shared.txt"
    target.write_text("original", encoding="utf-8")
    first = workspace.propose("shared.txt", "first")
    second = workspace.propose("shared.txt", "second")
    workspace.apply(first, approved=True)
    try:
        workspace.apply(second, approved=True)
    except ValueError:
        pass
    else:
        raise AssertionError("Ordered stale write accepted")
    if workspace.read("shared.txt") != "first":
        raise AssertionError("Ordered write lost")
    target.write_text("original", encoding="utf-8")
    barrier = threading.Barrier(workers)
    proposals = [workspace.propose("shared.txt", f"writer {i}") for i in range(workers)]

    def compete(proposal):
        barrier.wait(timeout=10)
        try:
            workspace.apply(proposal, approved=True)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(compete, proposals))
    if sum(results) != 1 or workspace.read("shared.txt") != f"writer {results.index(True)}":
        raise AssertionError("Concurrent write was lost")
    return {"ordered": "passed", "simultaneous": "passed", "rejected": workers - 1}


def resident_bytes():
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "peak", "working", "quota_peak_paged", "quota_paged",
                    "quota_peak_nonpaged", "quota_nonpaged", "pagefile", "peak_pagefile")]
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.WinDLL("psapi")
        psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
        if psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return counters.working
    except (OSError, AttributeError):
        pass
    return None


def run(seconds, workers, interval=0.5, report=None):
    if not 1 <= seconds <= 7200 or not 1 <= workers <= 8:
        raise ValueError("Use 1-7200 seconds and 1-8 workers")
    if not 0.1 <= interval <= 60:
        raise ValueError("Interval must be between 0.1 and 60 seconds")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        workspace = Workspace(root)
        conflicts = contention(workspace, root, workers)
        progress = [0] * workers
        stop = threading.Event()

        def exercise(worker):
            name = f"worker_{worker}.txt"
            (root / name).write_text("initial", encoding="utf-8")
            count = 0
            while not stop.is_set():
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
                progress[worker] = count
                remaining = deadline - time.monotonic()
                if remaining <= 0 or stop.wait(min(interval, remaining)) or time.monotonic() >= deadline:
                    break
            return count

        with (Path(report).open("x", encoding="utf-8") if report else nullcontext()) as stream:
            start = time.monotonic()
            deadline = start + seconds

            def record(event):
                if stream:
                    stream.write(json.dumps(dict(event, resident_bytes=resident_bytes())) + "\n")
                    stream.flush()

            record({"event": "start", "workers": workers, "target_seconds": seconds,
                    "interval": interval})
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [pool.submit(exercise, i) for i in range(workers)]
                try:
                    while True:
                        done, pending = wait(futures, timeout=60, return_when=FIRST_EXCEPTION)
                        for future in done:
                            future.result()
                        if not pending:
                            break
                        record({"event": "sample", "seconds": round(time.monotonic() - start, 2),
                                "iterations": list(progress)})
                finally:
                    stop.set()
            result = {"ok": True, "seconds": round(time.monotonic() - start, 2),
                      "workers": workers, "iterations": [f.result() for f in futures],
                      "contention": conflicts}
            record(dict(result, event="finish"))
            return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument("--report", help="Create a new JSONL file with start, samples and completion")
    args = parser.parse_args()
    print(json.dumps(run(args.seconds, args.workers, args.interval, args.report), indent=2))
