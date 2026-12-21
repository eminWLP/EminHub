"""Exercise corrupted recovery through the real WebView in disposable storage."""
import base64
import hashlib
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
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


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
    if size > 1_000_000:
        raise ValueError("Unexpected WebView frame size")
    mask = receive(sock, 4) if header[1] & 128 else None
    data = receive(sock, size)
    if mask:
        data = bytes(byte ^ mask[i % 4] for i, byte in enumerate(data))
    if header[0] & 15 == 9:
        send_frame(sock, 10, data)
        return {}
    return json.loads(data)


def evaluate(sock, expression, sequence):
    request = {"id": sequence, "method": "Runtime.evaluate", "params": {"expression": expression, "returnByValue": True}}
    send_frame(sock, 1, json.dumps(request).encode())
    while True:
        response = read_frame(sock)
        if response.get("id") == sequence:
            result = response.get("result", {})
            if "exceptionDetails" in result:
                raise RuntimeError("WebView evaluation failed")
            return result.get("result", {}).get("value")


def verify(exe):
    with tempfile.TemporaryDirectory(prefix="eh-recovery-", ignore_cleanup_errors=True) as tmp:
        root = Path(tmp) / "EminHub"
        root.mkdir()
        record = root / "studio-recovery.dat"
        record.write_bytes(b"original-corrupt-audit-record")
        original = hashlib.sha256(record.read_bytes()).digest()
        with socket.socket() as port_socket:
            port_socket.bind(("127.0.0.1", 0))
            port = port_socket.getsockname()[1]
        env = dict(os.environ, LOCALAPPDATA=tmp, APPDATA=tmp,
                   WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=f"--remote-debugging-address=127.0.0.1 --remote-debugging-port={port}")
        app = subprocess.Popen([str(exe.resolve())], env=env)
        try:
            deadline = time.monotonic() + 25
            targets = []
            while time.monotonic() < deadline and app.poll() is None:
                try:
                    with urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1) as response:
                        targets = json.load(response)
                    if targets:
                        break
                except OSError:
                    pass
                time.sleep(.2)
            if not targets:
                raise RuntimeError("WebView debugging target unavailable")
            url = urlsplit(targets[0]["webSocketDebuggerUrl"])
            with socket.create_connection(("127.0.0.1", port), timeout=8) as sock:
                key = base64.b64encode(os.urandom(16)).decode()
                sock.sendall((f"GET {url.path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n"
                              f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
                response = bytearray()
                while not response.endswith(b"\r\n\r\n"):
                    response.extend(receive(sock, 1))
                if b" 101 " not in response:
                    raise RuntimeError("WebSocket upgrade failed")
                for sequence in range(1, 150):
                    if evaluate(sock, "typeof state!=='undefined' && !state.recoveryReady && !!document.getElementById('prefState')?.textContent", sequence):
                        break
                    time.sleep(.1)
                else:
                    raise RuntimeError("Recovery error was not observed")
                evaluate(sock, "document.getElementById('theme').click(); send('remember',{dark:true,ticket:999}); true", 150)
                for sequence in range(151, 200):
                    if evaluate(sock, "document.getElementById('prefState').textContent.includes('Özgün kayıt korundu')", sequence):
                        break
                    time.sleep(.1)
                else:
                    raise RuntimeError("Autosave rejection was not observed")
                if hashlib.sha256(record.read_bytes()).digest() != original:
                    raise RuntimeError("Corrupt recovery record was overwritten")
                send_frame(sock, 1, json.dumps({"id": 201, "method": "Runtime.evaluate",
                                                "params": {"expression": "send('exit')"}}).encode())
            app.wait(timeout=10)
            print("Studio recovery test passed. Original SHA-256 preserved.")
        finally:
            if app.poll() is None:
                app.terminate()
                app.wait(timeout=10)


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist/EminHub-Studio/EminHub.exe")
