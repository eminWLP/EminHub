"""Summarize a single local soak run. Legacy sample-only logs remain incomplete."""
import argparse
import json
import math
from pathlib import Path


def summarize(lines, minimum=0, minimum_workers=1):
    previous = []
    memory = []
    samples = 0
    workers = target = elapsed = max_gap = 0
    finished = legacy = False
    for number, line in enumerate(lines, 1):
        if number > 256 or len(line) > 8192:
            raise ValueError("Report exceeds expected size")
        row = json.loads(line)
        if not isinstance(row, dict) or finished:
            raise ValueError("Unexpected report entry")
        resident = row.get("resident_bytes")
        if resident is not None:
            if type(resident) is not int or resident < 0:
                raise ValueError("Invalid memory sample")
            memory.append(resident)
        event = row.get("event")
        if number == 1 and event == "start":
            workers = row.get("workers")
            target = row.get("target_seconds")
            if (type(workers) is not int or not 1 <= workers <= 8
                    or type(target) is not int or not 1 <= target <= 7200):
                raise ValueError("Invalid run settings")
            continue
        counts = row.get("iterations")
        if not isinstance(counts, list) or any(type(n) is not int or n < 0 for n in counts):
            raise ValueError("Invalid iteration counts")
        if number == 1 and event is None:
            legacy = True
            workers = len(counts)
        if not 1 <= workers <= 8 or len(counts) != workers or any(
                new < old for new, old in zip(counts, previous)):
            raise ValueError("Worker count changed or progress reversed")
        previous = counts
        if legacy and event is None:
            samples += 1
            continue
        if legacy or event not in ("sample", "finish"):
            raise ValueError("Invalid event sequence")
        seconds = row.get("seconds")
        if type(seconds) not in (float, int) or not math.isfinite(seconds) or seconds < elapsed:
            raise ValueError("Invalid elapsed time")
        max_gap = max(max_gap, seconds - elapsed)
        elapsed = seconds
        if event == "sample":
            samples += 1
            continue
        conflicts = row.get("contention")
        if (row.get("ok") is not True or type(row.get("workers")) is not int
                or row["workers"] != workers or not all(counts)
                or elapsed < target or (workers > 1 and conflicts != {
                    "ordered": "passed", "simultaneous": "passed", "rejected": workers - 1})):
            raise ValueError("Failed or inconsistent completion record")
        finished = True
    if not workers:
        raise ValueError("Empty report")
    return {"ok": finished and elapsed >= minimum and workers >= minimum_workers,
            "completed": finished,
            "max_record_gap_seconds": None if legacy else round(max_gap, 2),
            "target_seconds": target or None, "seconds": None if legacy else elapsed,
            "workers": workers, "samples": samples, "iterations": previous,
            "total_iterations": sum(previous), "peak_sample_bytes": max(memory, default=None),
            "memory_delta_bytes": memory[-1] - memory[0] if len(memory) >= 2 else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--minimum-seconds", type=int, default=0)
    parser.add_argument("--minimum-workers", type=int, choices=range(1, 9), default=1)
    args = parser.parse_args()
    if args.minimum_seconds < 0:
        parser.error("Minimum duration must be nonnegative")
    try:
        with args.report.open(encoding="utf-8") as stream:
            result = summarize(iter(lambda: stream.readline(8193), ""), args.minimum_seconds,
                               args.minimum_workers)
    except (ValueError, OSError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["ok"] else 1)
