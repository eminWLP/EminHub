"""Measure isolated offline GUI self-tests, including process startup and shutdown."""
import argparse
import hashlib
import json
import math
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHASES = ("startup_ms", "project_switch_ms", "join_project_ms")


def parse_timings(raw, elapsed):
    def unique(pairs):
        values = dict(pairs)
        if len(values) != len(pairs):
            raise ValueError("Duplicate Studio timing")
        return values

    if len(raw) > 8192 or not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError("Invalid Studio timing output")
    prefix = "Studio timings: "
    line = raw.decode("utf-8").strip()
    if not line.startswith(prefix):
        raise ValueError("Missing Studio timings. Rebuild the test candidate.")
    data = json.loads(line[len(prefix):], object_pairs_hook=unique)
    if not isinstance(data, dict) or any(
        type(data.get(k)) not in (int, float) or not math.isfinite(data[k])
        or not 0 <= data[k] <= elapsed + 1 for k in PHASES
    ):
        raise ValueError("Invalid Studio timings")
    return {k: data[k] for k in PHASES}


def phase_summary(rows):
    result = {}
    for name in (*PHASES, "elapsed_ms"):
        values = sorted(row[name] for row in rows)
        n = len(values)
        result[name] = {"p50": values[(n-1)//2], "p95": values[(n*95-1)//100]}
    return result


def measure(exe, runs, output):
    if not 1 <= runs <= 100:
        raise ValueError("Expected between 1 and 100 runs")
    fingerprint = hashlib.sha256(exe.read_bytes()).hexdigest()
    with output.open("x", encoding="utf-8") as log:
        for cycle in range(runs):
            compact = cycle % 2 == 1
            command = [exe, "--self-test", "--timings"] + (["--compact"] if compact else [])
            if hashlib.sha256(exe.read_bytes()).hexdigest() != fingerprint:
                raise ValueError("The candidate changed during verification")
            with tempfile.TemporaryDirectory(prefix="eh-webview-") as work:
                # WebView2 may still be flushing its PID-specific cache after
                # the application exits. Leave TEMP under Windows management.
                start = time.perf_counter_ns()
                try:
                    process = subprocess.run(command, cwd=work, timeout=45, stdout=subprocess.PIPE,
                                             creationflags=subprocess.CREATE_NO_WINDOW)
                    code = process.returncode
                except subprocess.TimeoutExpired:
                    code = -1
                elapsed = round((time.perf_counter_ns() - start) / 1_000_000, 2)
                row = dict(cycle=cycle + 1, compact=compact, sha256=fingerprint,
                           elapsed_ms=elapsed, exit_code=code)
                if not code:
                    try:
                        row.update(parse_timings(process.stdout, elapsed))
                    except (ValueError, UnicodeError) as exc:
                        row["timing_error"] = str(exc)
                        print(json.dumps(row), file=log, flush=True)
                        raise RuntimeError(f"Invalid timing output on cycle {cycle+1}") from exc
                print(json.dumps(row), file=log, flush=True)
                if code:
                    raise RuntimeError(f"GUI check failed on cycle {cycle+1}, code {code}")
    if hashlib.sha256(exe.read_bytes()).hexdigest() != fingerprint:
        raise ValueError("The candidate changed during verification")
    rows = [json.loads(line) for line in output.read_text("utf-8").splitlines()]
    durations = sorted(r["elapsed_ms"] for r in rows)
    groups = {}
    for compact in (False, True):
        selected = [row for row in rows if row["compact"] == compact]
        if selected:
            groups["compact" if compact else "normal"] = dict(
                count=len(selected), phases=phase_summary(selected))
    return dict(count=len(rows), p95_ms=durations[(runs*95-1)//100], max_ms=durations[-1],
                phases=phase_summary(rows), windows=groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--exe", type=Path, default=ROOT / "dist/EminHub-Studio/EminHub.exe")
    args = parser.parse_args()
    print(json.dumps(measure(args.exe.resolve(strict=True), args.runs, args.output), indent=2))
