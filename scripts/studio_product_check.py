"""Measure a locally built Studio on synthetic fixtures without a personal profile."""
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "desktop/target/debug"
APP = BIN / "EminHub.exe"
LOADER = "86545b66cdb0603bc26b626fb9ad610cb6e71f28d468f5ea66df23b03dda96d5"


def loader():
    dest = BIN / "WebView2Loader.dll"
    if not dest.exists():
        sources = list(BIN.glob("build/webview2-com-sys/*/out/x64/WebView2Loader.dll"))
        if len(sources) != 1:
            raise RuntimeError("Expected exactly one x64 WebView2 loader")
        data = sources[0].read_bytes()
        if hashlib.sha256(data).hexdigest() != LOADER:
            raise RuntimeError("Review new WebView2 version")
        with dest.open("xb") as f:
            f.write(data)
    if hashlib.sha256(dest.read_bytes()).hexdigest() != LOADER:
        raise RuntimeError("Unexpected DLL")


def run(mode):
    start = time.monotonic()
    with subprocess.Popen([APP, "--self-test", "--timings", *mode], cwd=BIN,
                          creationflags=subprocess.CREATE_NO_WINDOW,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        root = psutil.Process(child.pid)
        cpu = {}
        peak = count = 0
        while child.poll() is None:
            if time.monotonic() - start > 50:
                child.kill()
                break
            try:
                processes = [root, *root.children(recursive=True)]
                count = max(count, len(processes))
                rss = 0
                for p in processes:
                    times = p.cpu_times()
                    cpu[p.pid] = times.user + times.system
                    rss += p.memory_info().rss
                peak = max(peak, rss)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            time.sleep(.075)
        out = child.communicate(timeout=5)[0]
    result = {}
    for line in out.splitlines():
        if line.startswith(b"Studio timings: "):
            result = json.loads(line.split(b": ", 1)[1])
    required = ["startup_ms", "project_switch_ms"]
    if "--no-research-tasks" not in mode:
        required.extend(["report", "code", "game", "movie", "channel", "clip", "task_resume"])
    return dict(mode=mode, timings=result, seconds=time.monotonic()-start,
                sampled_rss_sum_peak=peak, sampled_processes=count,
                sampled_cpu_s=sum(cpu.values()), code=child.returncode,
                passed=child.returncode == 0 and all(k in result for k in required),
                cost_try=0, user_actions=0, type="synthetic WebView2")


if __name__ == "__main__":
    loader()
    output = Path(tempfile.mkdtemp(prefix="studio-results-", dir=BIN))
    print(output, flush=True)
    failed = False
    with (output / "runs.jsonl").open("x") as log:
        for mode in [[], ["--compact"], ["--no-research-tasks"]]:
            row = run(mode)
            print(json.dumps(row), file=log, flush=True)
            print(row, flush=True)
            failed |= not row["passed"]
    raise SystemExit(int(failed))
