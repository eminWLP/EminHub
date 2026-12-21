"""Summarize a single local soak run. Legacy sample-only logs remain incomplete."""
import argparse
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path


def _records(lines, limit=256):
    def unique_fields(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("Duplicate report field")
        return fields

    for number, line in enumerate(lines, 1):
        if number > limit or len(line) > 8192:
            raise ValueError("Report exceeds expected size")
        row = json.loads(line, object_pairs_hook=unique_fields)
        if not isinstance(row, dict):
            raise ValueError("Invalid report entry")
        yield number, row


def summarize_studio(lines, minimum, memory=None):
    """Validate Studio's alternating durability cycles and optional Windows samples."""
    if type(minimum) is not int or minimum <= 0:
        raise ValueError("Studio requires a positive minimum duration")
    elapsed = gap = 0
    durations = []
    for number, row in _records(lines, limit=1500):
        if set(row) != {"cycle", "elapsed_s", "ms", "cancel"}:
            raise ValueError("Unexpected Studio fields")
        if any(type(row[key]) is not int or row[key] < 0 for key in ("cycle", "elapsed_s", "ms")):
            raise ValueError("Invalid Studio measurement")
        if row["cycle"] != number or row["cancel"] is not (number % 2 == 1):
            raise ValueError("Broken Studio cycle sequence")
        delta = row["elapsed_s"] - elapsed
        if (number > 1 and delta < 5) or row["ms"] >= (delta + 1) * 1000:
            raise ValueError("Inconsistent Studio timing")
        gap = max(gap, delta)
        elapsed = row["elapsed_s"]
        durations.append(row["ms"])
    if not durations:
        raise ValueError("Empty Studio report")
    samples = []
    previous = None
    first_stamp = None
    memory_gap = 0
    if memory is not None:
        for index, line in enumerate(memory, 1):
            if index > 500 or len(line) > 128:
                raise ValueError("Oversized Studio memory report")
            stamp, value = line.strip().split(",")
            current = datetime.fromisoformat(stamp)
            if current.tzinfo is None or (previous and current <= previous):
                raise ValueError("Invalid Studio memory timestamp")
            if not value.isascii() or not value.isdecimal() or int(value) <= 0:
                raise ValueError("Invalid Studio working set")
            if first_stamp is None:
                first_stamp = current
            if previous is not None:
                memory_gap = max(memory_gap, (current - previous).total_seconds())
            previous = current
            samples.append(int(value))
        if not samples:
            raise ValueError("Empty Studio memory report")
    ordered = sorted(durations)
    n = len(ordered)
    return {"ok": elapsed >= minimum and n >= 2, "seconds": elapsed, "cycles": n,
            "cancelled": (n + 1) // 2, "completed_answers": n // 2,
            "max_record_gap_seconds": gap, "p50_ms": ordered[(n - 1) // 2],
            "p95_ms": ordered[math.ceil(0.95 * n) - 1], "max_ms": ordered[-1],
            "memory_samples": len(samples), "peak_sample_bytes": max(samples, default=None),
            "memory_span_seconds": round((previous - first_stamp).total_seconds(), 3) if samples else None,
            "memory_max_gap_seconds": round(memory_gap, 3) if samples else None,
            "memory_delta_bytes": samples[-1] - samples[0] if len(samples) >= 2 else None}


def verify_studio_completion(report, memory, result):
    """Bind the selected samples to the runner's clean-exit receipt."""
    base = report.parent
    with (base / "completion.json").open(encoding="utf-8-sig") as stream:
        text = stream.read(8193)
    _, receipt = next(_records([text]))
    if (type(receipt.get("exit_code")) is not int or receipt["exit_code"] != 0
            or type(receipt.get("target_seconds")) is not int
            or not 1 <= receipt["target_seconds"] <= min(7200, result["seconds"])
            or type(receipt.get("elapsed_s")) is not int or receipt["elapsed_s"] != result["seconds"]
            or type(receipt.get("cycles")) is not int or receipt["cycles"] != result["cycles"]):
        raise ValueError("Studio completion does not match the measured cycles")
    paths = {"runner_sha256": base / "runner.exe", "log_sha256": report}
    if memory is not None:
        paths["memory_sha256"] = memory
        if "memory_span_seconds" in result and result["seconds"] >= 60:
            span = result["memory_span_seconds"]
            if span is None or span < result["seconds"] - 45:
                raise ValueError("Studio memory samples do not cover the run")
    if set(receipt) != set(paths) | {"cycles", "target_seconds", "elapsed_s", "exit_code"}:
        raise ValueError("Check the completion record and memory file selection")
    for key, path in paths.items():
        with path.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest().upper()
        if digest != receipt[key]:
            raise ValueError(f"Studio checksum mismatch: {key}")
    result.update(completed=True, target_seconds=receipt["target_seconds"],
                  runner_sha256=receipt["runner_sha256"])


def _interruption_counts(cycles):
    """Count expected files over complete rotations and one partial rotation."""
    turns, tail = divmod(cycles, 30)
    restored = manual = 0
    for index in range(30):
        repetitions = turns + (index < tail)
        written = set(range(1 + index % 5))
        external = {index // 5} - {5}
        restored += repetitions * len(written - {2} - external)
        manual += repetitions * len((written & {2}) | external)
    return {"restored_files": restored, "manual_files": manual}


def summarize_recovery(lines, minimum=0, *, interruptions=False):
    elapsed = cycles = gap = samples = 0
    finished = False
    target = None
    for samples, row in _records(lines):
        seconds = row.get("seconds")
        count = row.get("cycles")
        if finished or type(row.get("completed")) is not bool:
            raise ValueError("Invalid recovery sequence")
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= elapsed:
            raise ValueError("Invalid elapsed time")
        if type(count) is not int or count <= cycles:
            raise ValueError("Recovery progress must increase")
        if interruptions:
            duration = row.get("target_seconds")
            if (type(duration) is not int or not 1 <= duration <= 10800
                    or target not in (None, duration) or (row["completed"] and seconds < duration)):
                raise ValueError("Invalid interruption duration")
            target = duration
            counters = _interruption_counts(count)
        else:
            # Cycle zero and every third cycle thereafter exercise a stale write.
            stale = (count + 2) // 3
            counters = {"stale_rejections": stale, "restores": count - stale}
        for key, expected in counters.items():
            if type(row.get(key)) is not int or row[key] != expected:
                raise ValueError("Inconsistent recovery counters")
        gap = max(gap, seconds - elapsed)
        cycles, elapsed, finished = count, seconds, row["completed"]
    if not samples:
        raise ValueError("Empty report")
    return {"ok": finished and elapsed >= minimum and cycles >= (30 if interruptions else 2),
            "completed": finished, "seconds": elapsed, "records": samples,
            "cycles": cycles, **counters,
            "max_record_gap_seconds": round(gap, 2)}


def summarize(lines, minimum=0, minimum_workers=1):
    previous = []
    memory = []
    samples = 0
    workers = target = elapsed = max_gap = 0
    finished = legacy = False
    for number, row in _records(lines):
        if finished:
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
                or elapsed < target or (workers > 1 and (
                    not isinstance(conflicts, dict) or type(conflicts.get("rejected")) is not int
                    or conflicts != {"ordered": "passed", "simultaneous": "passed",
                                     "rejected": workers - 1}))):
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--studio", action="store_true", help="Validate Studio durability cycles")
    parser.add_argument("--memory-csv", type=Path, help="Studio working set samples")
    parser.add_argument("--check-completion", action="store_true",
                        help="Require matching Studio runner, logs and completion.json")
    mode.add_argument("--recovery", action="store_true", help="Check a selected recovery report")
    mode.add_argument("--interruptions", action="store_true", help="Check interrupted batch recovery")
    mode.add_argument("--minimum-workers", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--max-gap", type=int, help="Fail if any record gap exceeds this many seconds")
    args = parser.parse_args()
    if (args.memory_csv or args.check_completion) and not args.studio:
        parser.error("Memory and completion checks require --studio")
    if args.minimum_seconds < 0:
        parser.error("Minimum duration must be nonnegative")
    if args.max_gap is not None and args.max_gap <= 0:
        parser.error("Maximum gap must be positive")
    try:
        with args.report.open(encoding="utf-8") as stream:
            lines = iter(lambda: stream.readline(8193), "")
            if args.studio:
                if args.memory_csv:
                    with args.memory_csv.open(encoding="utf-8-sig") as memory:
                        result = summarize_studio(lines, args.minimum_seconds,
                                                  iter(lambda: memory.readline(129), ""))
                else:
                    result = summarize_studio(lines, args.minimum_seconds)
                if args.check_completion:
                    verify_studio_completion(args.report, args.memory_csv, result)
            elif args.recovery or args.interruptions:
                result = summarize_recovery(lines, args.minimum_seconds,
                                            interruptions=args.interruptions)
            else:
                result = summarize(lines, args.minimum_seconds, args.minimum_workers)
            if args.max_gap is not None:
                gap = result["max_record_gap_seconds"]
                result["gap_ok"] = gap is not None and gap <= args.max_gap
                if args.studio and args.memory_csv:
                    memory_gap = result["memory_max_gap_seconds"]
                    result["gap_ok"] &= memory_gap is not None and memory_gap <= args.max_gap
                result["ok"] &= result["gap_ok"]
    except (ValueError, OSError, OverflowError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["ok"] else 1)
