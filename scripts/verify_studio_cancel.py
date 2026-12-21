"""Verify cancel, stale reply suppression and retry via the actual Windows GUI."""
import json
import os
from pathlib import Path
import sqlite3
from contextlib import closing
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]


def verify(exe):
    for device in (False, True):
        verify_case(exe, device)


def verify_case(exe, device):
    requests = []
    residency_checks = []
    first_finishing = threading.Event()
    overlap = threading.Event()

    def hold_worker():
        deadline = time.monotonic() + 8
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as connection:
            while time.monotonic() < deadline:
                if connection.execute("SELECT 1 FROM gpu_tasks WHERE state='queued' AND job_id>1").fetchone():
                    break
                time.sleep(0.02)
        time.sleep(0.15)
        first_finishing.set()

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path == "/api/ps":
                residency_checks.append((len(requests), first_finishing.is_set()))
                if device and len(residency_checks) == 1:
                    hold_worker()
            if self.path not in ("/api/tags", "/api/ps"):
                return self.send_error(404)
            models = [{"name": "qwen3:8b", "size": 1000}] if self.path.endswith("tags") else []
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"models": models}).encode())

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            if self.path != "/api/chat" or not 0 < n <= 262144:
                return self.send_error(400)
            first = not device and not requests
            if not first and not first_finishing.is_set():
                overlap.set()
            requests.append(json.loads(self.rfile.read(n)))
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()

            def chunk(text, done):
                row = {"message": {"content": text}, "done": done}
                self.wfile.write((json.dumps(row) + "\n").encode())
                self.wfile.flush()

            if first:
                chunk("Yarım yanıt", False)
                # Hold the first response until the retry actually joins the queue.
                hold_worker()
                chunk("geri dönmemeli", True)
            else:
                chunk("Tekrar başarılı", True)

    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Stub) as server:
        db = Path(temp) / "EminHub/Compute/jobs.sqlite3"
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            app_temp = Path(temp) / "app-temp"
            app_temp.mkdir()
            env = dict(os.environ, EMINHUB_OLLAMA_PORT=str(server.server_port),
                       LOCALAPPDATA=temp, APPDATA=temp, TEMP=str(app_temp), TMP=str(app_temp),
                       WEBVIEW2_USER_DATA_FOLDER=str(Path(temp) / "webview"))
            env.pop("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", None)
            env.pop("WEBVIEW2_PIPE_FOR_SCRIPT_DEBUGGER", None)
            mode = "--device-cancel-test" if device else "--cancel-test"
            result = subprocess.run([exe, "--self-test", "--live", mode], env=env,
                           stdout=subprocess.PIPE,
                           timeout=45, cwd=exe.parent, creationflags=subprocess.CREATE_NO_WINDOW,
                           check=True)
            print(result.stdout.decode().strip())
            if overlap.is_set():
                raise RuntimeError("Retry did not wait for the original generation")
            if residency_checks != [(0, False), (0 if device else 1, True)]:
                raise RuntimeError("Model residency was not checked after acquiring the worker")
            with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as connection:
                states = connection.execute(
                    "SELECT state,cancellation_reason,started_at IS NOT NULL FROM gpu_tasks ORDER BY job_id"
                ).fetchall()
            reason = "device_selection" if device else None
            if states != [("cancelled", reason, not device), ("completed", None, True)]:
                raise RuntimeError("Unexpected job states after cancellation and retry")
        finally:
            server.shutdown()
            worker.join(timeout=5)
    if len(requests) != (1 if device else 2) or requests[0] != requests[-1] or len(requests[-1]["messages"]) != 1:
        raise RuntimeError("Retry included an unexpected history or changed input")
    print(f"Studio {mode} passed. Local chat requests: {len(requests)}.")


if __name__ == "__main__":
    verify(ROOT / "dist/EminHub-Studio/EminHub.exe")
