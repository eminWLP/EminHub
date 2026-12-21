"""Exercise recovery using an EminHub binary built with --features ui-automation."""
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
STARTUP_TIMEOUT = 120
HTTP = build_opener(ProxyHandler({}))


def receive(sock, size):
    data = bytearray()
    while len(data) < size:
        part = sock.recv(size - len(data))
        if not part:
            raise EOFError("WebView connection closed")
        data.extend(part)
    return bytes(data)


def send_frame(sock, opcode, data):
    size = len(data)
    if size >= 65536:
        raise ValueError("Frame too large")
    mask = os.urandom(4)
    header = bytes([0x80 | opcode, 0x80 | size]) if size < 126 else bytes([0x80 | opcode, 0xfe]) + struct.pack("!H", size)
    sock.sendall(header + mask + bytes(byte ^ mask[i % 4] for i, byte in enumerate(data)))


def read_frame(sock):
    header = receive(sock, 2)
    size = header[1] & 127
    if size == 126:
        size = struct.unpack("!H", receive(sock, 2))[0]
    elif size == 127:
        size = struct.unpack("!Q", receive(sock, 8))[0]
    if size > 12_000_000:
        raise ValueError("Unexpected WebView frame size")
    mask = receive(sock, 4) if header[1] & 128 else None
    data = receive(sock, size)
    if mask:
        data = bytes(byte ^ mask[i % 4] for i, byte in enumerate(data))
    opcode = header[0] & 15
    if opcode == 8:
        raise EOFError("WebView closed the debugging connection")
    if opcode == 9:
        send_frame(sock, 10, data)
        return {}
    if opcode == 10:
        return {}
    if opcode != 1 or not header[0] & 0x80:
        raise ValueError("Unexpected WebView frame")
    return json.loads(data)


def cdp_call(sock, method, params, sequence):
    request = {"id": sequence, "method": method, "params": params}
    send_frame(sock, 1, json.dumps(request).encode())
    while True:
        response = read_frame(sock)
        if response.get("id") == sequence:
            if "error" in response or "exceptionDetails" in response.get("result", {}):
                raise RuntimeError(f"WebView {method} failed: {response}")
            return response.get("result", {})


def evaluate(sock, expression, sequence):
    result = cdp_call(sock, "Runtime.evaluate", {"expression": expression, "returnByValue": True}, sequence)
    return result.get("result", {}).get("value")


def connect_websocket(port, path, timeout):
    sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    try:
        key = base64.b64encode(os.urandom(16)).decode()
        sock.sendall((f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n"
                      f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        response = bytearray()
        while not response.endswith(b"\r\n\r\n"):
            if len(response) >= 16384:
                raise ValueError("WebSocket upgrade headers too large")
            response.extend(receive(sock, 1))
        expected = base64.b64encode(hashlib.sha1(
            (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()
        ).digest())
        headers = bytes(response).split(b"\r\n")
        if b" 101 " not in headers[0] or not any(
            line.lower().startswith(b"sec-websocket-accept:") and line.split(b":", 1)[1].strip() == expected
            for line in headers[1:]
        ):
            raise RuntimeError(f"WebSocket upgrade rejected: {headers[0]!r}")
        return sock
    except (OSError, EOFError, ValueError, RuntimeError):
        sock.close()
        raise


def active_port(profile):
    # Chromium writes this file after binding port 0. WebView2 may use EBWebView.
    for path in (profile / "DevToolsActivePort", profile / "EBWebView/DevToolsActivePort"):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
            port = int(lines[0])
            if 0 < port < 65536 and len(lines) > 1 and lines[1].startswith("/devtools/browser/"):
                return port
        except (OSError, ValueError, IndexError):
            continue  # The file can be absent or partially written during startup.
    return None


def page_paths(targets, port):
    paths = []
    for target in targets:
        if not isinstance(target, dict) or target.get("type") != "page":
            continue
        try:
            url = urlsplit(target.get("webSocketDebuggerUrl", ""))
            if (url.scheme == "ws" and url.hostname in ("127.0.0.1", "localhost", "::1")
                    and url.port == port and url.path.startswith("/devtools/page/")):
                paths.append(url.path)
        except ValueError:
            continue
    return paths


def wait_tick(app, deadline):
    remaining = deadline - time.monotonic()
    if remaining > 0:
        try:
            app.wait(timeout=min(0.2, remaining))
        except subprocess.TimeoutExpired:
            pass


def wait_for_webview(app, profile, details, timeout=STARTUP_TIMEOUT, ready=None):
    deadline = time.monotonic() + timeout
    ready = ready or "typeof state!=='undefined' && !state.recoveryReady && !!document.getElementById('prefState')?.textContent"
    while time.monotonic() < deadline:
        code = app.poll()
        if code is not None:
            raise RuntimeError(f"EminHub exited before WebView was ready (exit {code})")
        port = active_port(profile)
        details["port"] = port
        if port is None:
            details["stage"] = "DevToolsActivePort not yet available"
        else:
            try:
                remaining = min(2, max(0.01, deadline - time.monotonic()))
                with HTTP.open(f"http://127.0.0.1:{port}/json/list", timeout=remaining) as response:
                    targets = json.load(response)
                if not isinstance(targets, list):
                    raise ValueError("Unexpected debugging target response")
                details["targets"] = [target.get("type") for target in targets if isinstance(target, dict)]
                details["stage"] = "no ready application page"
                for path in page_paths(targets, port):
                    remaining = min(2, deadline - time.monotonic())
                    if remaining <= 0:
                        break
                    try:
                        sock = connect_websocket(port, path, remaining)
                    except (OSError, EOFError, ValueError, RuntimeError) as error:
                        details["stage"] = f"WebSocket not ready: {error}"
                        continue
                    try:
                        if evaluate(sock, ready, 1) is True:
                            sock.settimeout(10)
                            return sock
                        details["page"] = evaluate(sock, "({ready:document.readyState,state:typeof state,send:typeof send})", 2)
                    except (OSError, EOFError, ValueError, RuntimeError) as error:
                        details["stage"] = f"Page evaluation not ready: {error}"
                        sock.close()
                        continue
                    sock.close()
            except (OSError, EOFError, ValueError, RuntimeError) as error:
                details["stage"] = f"debug endpoint or page not ready: {error}"
        wait_tick(app, deadline)
    raise RuntimeError("Timed out waiting for the WebView recovery page")


def process_snapshot():
    if os.name != "nt":
        return []
    try:
        result = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True,
                                text=True, errors="replace", timeout=8, check=True)
        return sorted((row[0], row[1]) for row in csv.reader(io.StringIO(result.stdout))
                      if len(row) >= 2 and row[0].lower() in ("eminhub.exe", "msedgewebview2.exe"))
    except (OSError, subprocess.SubprocessError) as error:
        return [("snapshot unavailable", str(error))]


def log_tail(path):
    with path.open("rb") as stream:
        stream.seek(0, os.SEEK_END)
        stream.seek(max(0, stream.tell() - 8192))
        return stream.read().decode("utf-8", errors="replace")


def stop_app(app):
    if app.poll() is None:
        app.terminate()
        try:
            app.wait(timeout=10)
        except subprocess.TimeoutExpired:
            app.kill()
            app.wait(timeout=10)


def automation_environment(base):
    # Avoid inherited WebView overrides. The test build configures its own profile
    # and debugger through the WebView2 API, including on elevated CI hosts.
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("WEBVIEW2_")}
    app_temp = base / "app-temp"
    app_temp.mkdir()
    env.update(LOCALAPPDATA=str(base), APPDATA=str(base), TEMP=str(app_temp), TMP=str(app_temp))
    return env


def verify(exe):
    with tempfile.TemporaryDirectory(prefix="eh-recovery-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        root = base / "EminHub"
        root.mkdir()
        record = root / "studio-recovery.dat"
        record.write_bytes(b"original-corrupt-audit-record")
        original = hashlib.sha256(record.read_bytes()).digest()
        profile = base / "webview"
        env = automation_environment(base)
        before = process_snapshot()
        details = {}
        stdout, stderr = base / "stdout.log", base / "stderr.log"
        with stdout.open("wb") as out, stderr.open("wb") as err:
            app = subprocess.Popen([str(exe.resolve()), "--ui-automation", str(base)],
                                   env=env, stdout=out, stderr=err)
            try:
                with wait_for_webview(app, profile, details) as sock:
                    evaluate(sock, "document.getElementById('theme').click(); send('remember',{dark:true,ticket:999}); true", 2)
                    deadline = time.monotonic() + 30
                    sequence = 3
                    while time.monotonic() < deadline:
                        if app.poll() is not None:
                            raise RuntimeError(f"EminHub exited during autosave (exit {app.returncode})")
                        if evaluate(sock, "document.getElementById('prefState').textContent.includes('Özgün kayıt korundu')", sequence):
                            break
                        sequence += 1
                        wait_tick(app, deadline)
                    else:
                        raise RuntimeError("Autosave rejection was not observed")
                    if hashlib.sha256(record.read_bytes()).digest() != original:
                        raise RuntimeError("Corrupt recovery record was overwritten")
                    send_frame(sock, 1, json.dumps({"id": sequence + 1, "method": "Runtime.evaluate",
                                                    "params": {"expression": "send('exit')"}}).encode())
                code = app.wait(timeout=20)
                if code != 0:
                    raise RuntimeError(f"EminHub exited with code {code}")
                if hashlib.sha256(record.read_bytes()).digest() != original:
                    raise RuntimeError("Corrupt recovery record was overwritten during shutdown")
            except Exception as error:
                details["exit_before_cleanup"] = app.poll()
                current = process_snapshot()
                details["processes_before"] = before
                details["processes_at_failure"] = current
                details["previous_processes_still_alive"] = sorted(set(before) & set(current))
                stop_app(app)
                details["stdout_tail"] = log_tail(stdout)
                details["stderr_tail"] = log_tail(stderr)
                raise RuntimeError(f"{error}; WebView diagnostics: {json.dumps(details, ensure_ascii=False)}") from error
            finally:
                stop_app(app)
        print("Studio recovery test passed. Original SHA-256 preserved.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "desktop/target/release/EminHub.exe")
