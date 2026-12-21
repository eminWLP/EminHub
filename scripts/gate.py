"""Run the repository quality gate. Requires the existing Python and Rust tools."""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop"


@dataclass
class Result:
    name: str
    status: str
    seconds: float
    note: str


def probe(command):
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None


def rustfmt_command():
    if probe(["rustfmt", "--version"]) and probe(["cargo", "fmt", "--version"]):
        return ["cargo", "fmt", "--check"]
    toolchains = probe(["rustup", "toolchain", "list"]) or ""
    names = [line.split()[0] for line in toolchains.splitlines() if line.strip()]
    names.sort(key=lambda name: ("windows-msvc" not in name, name))
    for name in names:
        prefix = ["rustup", "run", name]
        if probe([*prefix, "rustfmt", "--version"]) and probe([*prefix, "cargo", "fmt", "--version"]):
            return [*prefix, "cargo", "fmt", "--check"]
    return None


def stop_process(process):
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
            )
        except (OSError, subprocess.SubprocessError):
            pass
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if process.poll() is None:
        process.kill()
    process.wait()


def run_step(name, command, cwd, timeout):
    start = time.monotonic()
    status, note = "FAIL", ""
    print(f"\n>>> {name}", flush=True)
    if command is None:
        return Result(name, status, 0, "rustfmt bulunamadı")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        process = subprocess.Popen(
            command, cwd=cwd, env=env, start_new_session=os.name != "nt",
        )
        try:
            code = process.wait(timeout=timeout)
            status = "PASS" if code == 0 else "FAIL"
            note = f"exit {code}"
        except subprocess.TimeoutExpired:
            stop_process(process)
            status, note = "TIMEOUT", f"{timeout}s sınırı"
        except KeyboardInterrupt:
            stop_process(process)
            raise
    except OSError as error:
        note = f"Başlatılamadı: {error}"
    return Result(name, status, time.monotonic() - start, note)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fast", action="store_true", help="Varsayılan hızlı kapı")
    mode.add_argument("--full", action="store_true", help="Temiz paket ve WebView2 dahil")
    args = parser.parse_args(argv)
    python = sys.executable
    steps = [
        ("IPC ve kurallar", [python, "-m", "unittest", "discover", "-s", "tests", "-p", "test_ai_contracts.py"], ROOT, 120),
        ("Test matrisi", [python, "scripts/check_test_matrix.py"], ROOT, 120),
        ("Bağımsız yazıcılar", [python, "scripts/check_process_writes.py"], ROOT, 360),
        ("Benchmark ayrımı", [python, "scripts/check_benchmark_splits.py", "benchmarks/cases.json",
                              "benchmarks/cases-holdout.json", "benchmarks/cases-validation-v2.json"], ROOT, 120),
        ("Genişletilmiş benchmark ayrımı", [python, "scripts/check_benchmark_splits.py", "benchmarks/cases-expanded.json",
                                            "benchmarks/cases-holdout.json", "benchmarks/cases-validation-v2.json"], ROOT, 120),
        ("Taşınabilir arşiv", [python, "scripts/check_portable.py"], ROOT, 120),
        ("kontrol", [python, "scripts/kontrol.py"], ROOT, 360),
        ("Rust fmt", rustfmt_command(), DESKTOP, 120),
        ("Rust clippy", ["cargo", "clippy", "--locked", "--all-targets", "--", "-D", "warnings"], DESKTOP, 900),
        ("Rust test", ["cargo", "test", "--locked"], DESKTOP, 900),
    ]
    if args.full:
        steps.append(("Rollback", [python, "scripts/verify_rollback.py"], ROOT, 180))
        steps.append(("Studio kaynak", [python, "scripts/verify_studio_source.py"], ROOT, 1800))
    results = [run_step(*step) for step in steps]
    print("\nADIM | DURUM | SÜRE | NOT", flush=True)
    for result in results:
        print(f"{result.name} | {result.status} | {result.seconds:.1f}s | {result.note}", flush=True)
    return 0 if all(result.status == "PASS" for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
