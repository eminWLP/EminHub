"""Measure end-to-end Studio CLI retrieval on synthetic Turkish text only."""
import argparse
from contextlib import nullcontext
import hashlib
import json
import math
import re
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def percentile(values, fraction):
    if not values or not 0 < fraction <= 1:
        raise ValueError("Expected measurements and a positive fraction up to 1")
    return sorted(values)[math.ceil(len(values) * fraction) - 1]


def sample(cli, root, idx):
    query = f"ışık{idx:04d}"
    start = time.perf_counter_ns()
    result = subprocess.run([cli, "ranked", root, query], capture_output=True, check=True, timeout=30)
    elapsed = (time.perf_counter_ns() - start) / 1_000_000
    rows = json.loads(result.stdout)
    if (len(rows) != 1 or rows[0]["path"] != f"belge-{idx:04d}.md"
            or rows[0]["line"] != 2 or f"IŞIK{idx:04d}" not in rows[0]["text"]):
        raise ValueError(f"Incorrect result for synthetic query {query}")
    return round(elapsed, 3)


def query_indices(count, runs):
    if type(count) is not int or type(runs) is not int or not 1 <= count <= 9000 or not 1 <= runs <= 1000:
        raise ValueError("Choose 1-9000 documents and 1-1000 queries")
    step = 7919
    while math.gcd(step, count) != 1:
        step += 1
    return [(i * step) % count for i in range(runs)]


def validate_destinations(output, samples_log):
    paths = [p for p in (output, samples_log) if p is not None]
    if len({p.resolve() for p in paths}) != len(paths):
        raise ValueError("Output and progress log must be different files")
    if any(p.exists() or p.is_symlink() for p in paths):
        raise ValueError("Output and progress log must be new files")


def verify_log(path):
    """Reject incomplete or inconsistent progress logs before reporting results."""
    events = []
    with path.open(encoding="utf-8") as stream:
        for line in iter(lambda: stream.readline(4097), ""):
            if len(line) > 4096 or len(events) >= 1003:
                raise ValueError("Search log exceeds its size limit")
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("Invalid search log record")
            events.append(row)
    if len(events) < 4 or events[0].get("event") != "start":
        raise ValueError("Missing search log start")
    start = events[0]
    indices = query_indices(start.get("documents"), start.get("queries"))
    fingerprint = start.get("cli_sha256")
    if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        raise ValueError("Invalid executable fingerprint")
    if len(events) != len(indices) + 3 or any(r.get("cli_sha256") != fingerprint for r in events):
        raise ValueError("Incomplete or inconsistent search log")
    def timing(row, event, index):
        ms = row.get("ms")
        if (row.get("event") != event or type(row.get("index")) is not int
                or row["index"] != index or type(ms) not in (int, float)
                or not math.isfinite(ms) or ms < 0):
            raise ValueError("Invalid search timing record")
        return ms
    first = timing(events[1], "first", start["documents"] - 1)
    times = [timing(row, "sample", index) for row, index in zip(events[2:-1], indices)]
    end = events[-1]
    if end.get("event") != "finish" or type(end.get("correct_queries")) is not int or end["correct_queries"] != len(times):
        raise ValueError("Missing search log completion")
    return {"cli_sha256": fingerprint, "documents": start["documents"],
            "correct_queries": len(times), "first_ms": first,
            "median_ms": percentile(times, 0.5), "p95_ms": percentile(times, 0.95),
            "max_ms": max(times)}


def measure(cli, count, runs, samples_log=None):
    if not 1 <= count <= 9000 or not 1 <= runs <= 1000:
        raise ValueError("Choose 1-9000 documents and 1-1000 queries")
    fingerprint = hashlib.sha256(cli.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="studio-retrieval-") as directory:
        root = Path(directory)
        for idx in range(count):
            path = root / f"belge-{idx:04d}.md"
            path.write_text(f"# Üretim planı {idx}\nIŞIK{idx:04d} çekim ayarı\n"
                            + "Sahne ve kamera açılarını gözden geçir.\n" * 12, encoding="utf-8")
        indices = query_indices(count, runs)
        with (samples_log.open("x", encoding="utf-8") if samples_log else nullcontext()) as log:
            def record(event, **fields):
                if log:
                    print(json.dumps(dict(event=event, cli_sha256=fingerprint, **fields)),
                          file=log, flush=True)

            record("start", documents=count, queries=runs)
            try:
                cold = sample(cli, root, count - 1)
                record("first", index=count - 1, ms=cold)
                times = []
                for index in indices:
                    elapsed = sample(cli, root, index)
                    times.append(elapsed)
                    record("sample", index=index, ms=elapsed)
                if hashlib.sha256(cli.read_bytes()).hexdigest() != fingerprint:
                    raise ValueError("The search executable changed during measurement")
                record("finish", correct_queries=len(times))
            except Exception as exc:
                record("failed", error_type=type(exc).__name__)
                raise
        return {"format": 1, "mode": "ranked_cli_with_process_start",
                "cli_sha256": fingerprint, "unique_queries": len(set(indices)),
                "documents": count, "correct_queries": runs, "first_ms": cold,
                "median_ms": percentile(times, 0.5), "p95_ms": percentile(times, 0.95),
                "max_ms": max(times), "samples_ms": times}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--documents", type=int, default=1000)
    parser.add_argument("--queries", type=int, default=100)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cli", type=Path, default=ROOT / "dist/EminHub-Studio/eminhub-cli.exe")
    parser.add_argument("--samples-log", type=Path, help="Create a new JSONL progress log")
    parser.add_argument("--check-log", type=Path, help="Verify a completed JSONL progress log")
    args = parser.parse_args()
    if args.check_log:
        if args.output or args.samples_log:
            parser.error("--check-log cannot be combined with output options")
        try:
            print(json.dumps(verify_log(args.check_log), indent=2))
        except (OSError, ValueError, OverflowError, RecursionError) as exc:
            parser.error(str(exc))
        raise SystemExit(0)
    try:
        validate_destinations(args.output, args.samples_log)
        query_indices(args.documents, args.queries)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    result = measure(args.cli.resolve(strict=True), args.documents, args.queries, args.samples_log)
    if args.output:
        with args.output.open("x", encoding="utf-8") as out:
            json.dump(result, out, indent=2)
    print(json.dumps({k: v for k, v in result.items() if k != "samples_ms"}))
