"""Run Studio's live WebView2 test on an isolated local Ollama port without downloads."""
import argparse
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import socket
from statistics import median
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]


def resident(port):
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", "/api/ps")
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError("Unable to confirm local model state")
        return any(row["name"] == "qwen3:8b" for row in json.load(response)["models"])
    finally:
        conn.close()


def warm_summary(rows):
    if not rows:
        raise ValueError("Expected warm measurements")
    result = {"samples": len(rows)}
    for field in ("first_ms", "complete_ms"):
        values = [row[field] for row in rows]
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("Invalid duration")
        result[field] = dict(min=min(values), median=median(values), max=max(values))
    if any(row["first_ms"] > row["complete_ms"] for row in rows):
        raise ValueError("First text after completion")
    return result


def verify(exe=ROOT / "dist/EminHub-Studio/EminHub.exe", *, compare=False, cancel=False,
           repeats=1):
    if type(repeats) is not int or not 1 <= repeats <= 30 or (repeats > 1 and not compare):
        raise ValueError("Use --compare for 1 to 30 warm measurements")
    home = Path.home()
    server = home / "AppData/Local/Programs/Ollama/ollama.exe"
    models = Path(os.environ.get("OLLAMA_MODELS", str(home / ".ollama/models")))
    if not server.is_file() or not (models / "manifests/registry.ollama.ai/library/qwen3/8b").is_file():
        raise SystemExit("Local Ollama and qwen3:8b are required. No downloads attempted.")
    studio = exe.parent
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = dict(os.environ, OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_NO_CLOUD="1",
               OLLAMA_MODELS=str(models), OLLAMA_KEEP_ALIVE="5m" if compare else "0",
               OLLAMA_CONTEXT_LENGTH="4096",
               EMINHUB_OLLAMA_PORT=str(port))
    opts = dict(env=env, creationflags=subprocess.CREATE_NO_WINDOW, cwd=studio)
    start = time.monotonic()
    # Model workers can outlive the server briefly. Keep their working
    # directory outside the disposable Studio installation on Windows.
    with subprocess.Popen([server, "serve"], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, env=env, cwd=server.parent,
                          creationflags=subprocess.CREATE_NO_WINDOW) as local:
        try:
            while time.monotonic() - start < 25:
                if local.poll() is not None:
                    raise SystemExit(f"Ollama stopped during startup ({local.returncode})")
                with socket.socket() as conn:
                    conn.settimeout(0.5)
                    if conn.connect_ex(("127.0.0.1", port)) == 0:
                        break
                time.sleep(0.25)
            else:
                raise SystemExit("Local Ollama startup timed out")
            runs = ["cold"] + ["warm"] * repeats if compare else []
            measurements = []
            if cancel:
                runs.append("cancel")
            for mode in runs or ["single"]:
                warm = mode != "cold"
                if compare and (local.poll() is not None or resident(port) != warm):
                    raise RuntimeError("Unexpected local model state, comparison aborted")
                args = [exe, "--self-test", "--live"]
                if mode == "cancel":
                    args.append("--live-cancel")
                result = subprocess.run(args,
                                        stdout=subprocess.PIPE, timeout=285, check=True, **opts)
                line = result.stdout.decode().strip()
                if compare or cancel:
                    timing = json.loads(line.removeprefix("Studio timings: "))
                    first = "retry_first_ms" if mode == "cancel" else "first_ms"
                    if not 0 <= timing[first] <= timing["complete_ms"]:
                        raise ValueError("Inconsistent response timestamps")
                    if mode == "warm":
                        measurements.append(timing)
                    print(mode, line, flush=True)
                else:
                    print(line)
            if len(measurements) > 1:
                print("Warm same-prompt timings:", json.dumps(warm_summary(measurements)))
            print(f"Live Studio qwen3:8b self-test passed in {time.monotonic()-start:.1f}s")
        finally:
            if local.poll() is None:
                local.terminate()
                local.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Compare unloaded and resident Qwen3")
    parser.add_argument("--cancel", action="store_true", help="Cancel at first text and retry")
    parser.add_argument("--repeats", type=int, default=1, help="Warm same-prompt runs (1-30)")
    options = parser.parse_args()
    if not 1 <= options.repeats <= 30 or (options.repeats > 1 and not options.compare):
        parser.error("Use --compare for 1 to 30 warm measurements")
    verify(compare=options.compare, cancel=options.cancel, repeats=options.repeats)
