"""Watch a single local Studio run and publish a checked summary on completion."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time


def inspect_run(folder, minimum, *, completed):
    report = folder / "studio-soak.jsonl"
    memory = folder / "memory.csv"
    command = [sys.executable, str(Path(__file__).with_name("summarize_soak.py")),
               str(report), "--studio", "--minimum-seconds", str(minimum),
               "--max-gap", "20"]
    if completed or memory.exists():
        command.extend(["--memory-csv", str(memory)])
    if completed:
        command.append("--check-completion")
    for _ in range(3):
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if result.returncode != 2:
            break
        time.sleep(1)
    if result.returncode not in (0, 1):
        raise ValueError(result.stderr)
    return json.loads(result.stdout)


def status(folder, minimum):
    """Read progress without publishing a summary or declaring success prematurely."""
    log = folder / "studio-soak.jsonl"
    finished = (folder / "completion.json").exists()
    if not finished and not log.exists():
        return {"state": "waiting", "verified": False}
    report = inspect_run(folder, minimum, completed=finished)
    ok = report.pop("ok")
    if finished:
        state = "verified" if ok else "failed"
    elif time.time() - log.stat().st_mtime > 120:
        state = "stalled"
    else:
        state = "running"
    return dict(report, state=state, verified=finished and ok,
                minimum_remaining_seconds=max(0, minimum - report["seconds"]))


def watch(folder, minimum, timeout):
    report = folder / "studio-soak.jsonl"
    receipt = folder / "completion.json"
    deadline = time.monotonic() + timeout
    while not receipt.exists():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("No completion receipt before the deadline")
        if report.exists() and time.time() - report.stat().st_mtime > 120:
            raise TimeoutError("Studio log stopped advancing for two minutes")
        time.sleep(min(5, remaining))
    checked = inspect_run(folder, minimum, completed=True)
    if checked["ok"]:
        destination = folder / "verified-summary.json"
        payload = json.dumps(checked, indent=2).encode("utf-8")
        try:
            with destination.open("xb") as output:
                output.write(payload)
        except FileExistsError:
            with destination.open("rb") as existing:
                if existing.read(len(payload) + 1) != payload:
                    raise ValueError("Existing summary differs from the checked run")
    print(json.dumps(checked, indent=2))
    return int(not checked["ok"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--minimum", type=int, default=7200)
    parser.add_argument("--timeout", type=int, default=7500)
    parser.add_argument("--status", action="store_true", help="Inspect once without writing files")
    args = parser.parse_args()
    if not args.folder.is_dir() or not 1 <= args.minimum <= 7200 or not 1 <= args.timeout <= 86400:
        parser.error("Expected a run directory and valid durations")
    try:
        if args.status:
            progress = status(args.folder, args.minimum)
            print(json.dumps(progress, indent=2))
            raise SystemExit(int(progress["state"] in ("stalled", "failed")))
        raise SystemExit(watch(args.folder, args.minimum, args.timeout))
    except (OSError, ValueError, TimeoutError, subprocess.TimeoutExpired) as error:
        parser.error(str(error))
