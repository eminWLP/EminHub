"""Check Python/Rust compatibility using only a disposable synthetic workspace."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from eminhub.memory import Memory
from eminhub.workspace import Workspace
from eminhub.checkpoint import create_checkpoint, restore_proposals
from eminhub.handoff import plan, preview, save_checkpoint, resume_checkpoint
from eminhub.semantic import SemanticIndex
if __package__:
    from .verify_handoff_exchange import verify as verify_exchange
else:
    from verify_handoff_exchange import verify as verify_exchange

CLI = ROOT / "dist/EminHub-Rust/eminhub-cli.exe"


def verify_vectors(base, ws):
    """Optional loopback stub on a dedicated ephemeral port."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread
    import socket

    class Synthetic:
        def model_digest(self, model):
            return "a" * 64

        def embed(self, model, texts):
            return [[1.0, 2.0] for _ in texts]

    class Handler(BaseHTTPRequestHandler):
        def reply(self, payload):
            raw = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            self.reply({"models": [{"name": "fixture", "digest": "a" * 64}]})

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.reply({"embeddings": Synthetic().embed("fixture", data["input"])})

        def log_message(self, *args):
            pass

    class Exclusive(HTTPServer):
        allow_reuse_address = False

        def server_bind(self):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            super().server_bind()

    with Exclusive(("127.0.0.1", 0), Handler) as server:
        old_port = os.environ.get("EMINHUB_OLLAMA_PORT")
        os.environ["EMINHUB_OLLAMA_PORT"] = str(server.server_port)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            old, new = base / "legacy.db", base / "rust.db"
            SemanticIndex(ws, old, Synthetic(), "fixture").build()
            rows = run("hybrid", ws.root, old, "fixture", "external")
            assert rows[0]["sources"] == ["text", "semantic"]
            assert run("index", ws.root, new, "fixture", "--approve")["files"] == 1
            index = SemanticIndex(ws, new, Synthetic(), "fixture", create=False)
            assert index.query("external")[0]["path"] == "a.txt"
            (ws.root / "a.txt").write_bytes(b"new")
            assert not run("semantic", ws.root, old, "fixture", "external")
        finally:
            if old_port is None:
                os.environ.pop("EMINHUB_OLLAMA_PORT", None)
            else:
                os.environ["EMINHUB_OLLAMA_PORT"] = old_port
            server.shutdown()
            worker.join(timeout=3)


def run(*args, data=b"", reject=False):
    result = subprocess.run([CLI, *args],
                            input=data, capture_output=True, timeout=30)
    if reject:
        assert result.returncode != 0
        return
    result.check_returncode()
    return json.loads(result.stdout)


def verify_handoffs():
    from itertools import product
    quotas = ("available", "low", "exhausted", "unknown")
    checked = 0
    for codex, antigravity, urgent, preferred in product(
            quotas, quotas, (False, True), ("auto", "codex", "antigravity")):
        args = dict(kind="code", codex=codex, antigravity=antigravity, urgent=urgent,
                    preferred=preferred, shareable=True)
        data = json.dumps(dict(goal="İşlem testi", **args)).encode()
        response = run("handoff", data=data)
        assert response["agent"] == plan(**args)[0], args
        assert response["reason"] in response["preview"]
        checked += 1
    rejected = 0
    for key, text in product(("goal", "remaining", "check", "done"), (
        '{"password":"synthetic_example"}', "Authorization: Bearer synthetic_example",
        "export SERVICE_API_KEY=synthetic_example", "şifre=synthetic_example",
    )):
        args = {"goal": "Test", "kind": "code", key: text}
        try:
            preview(**args)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Python accepted sensitive {key}")
        run("handoff", data=json.dumps(args).encode(), reject=True)
        rejected += 1
    print(f"Matched {checked} routing choices and {rejected} rejected handoffs")


def verify_task_resume(base):
    root = base / "handoff-project"
    root.mkdir()
    source = root / "source.py"
    source.write_bytes(b"\xef\xbb\xbfexample\r\n")
    save_checkpoint(root, "python", "İncele", "review", paths=["source.py"], approved=True)
    folder = root / "workspaces/handoffs"
    python_file = folder / "python.json"
    rust_file = base / "rust-task.json"
    request = json.dumps(dict(goal="İncele", kind="review", paths=["source.py"])).encode()
    run("handoff-save", root, rust_file, data=request, reject=True)
    assert not rust_file.exists()
    run("handoff-save", root, rust_file, "--approve", data=request)
    run("handoff-save", root, rust_file, "--approve", data=request, reject=True)
    (folder / "rust.json").write_bytes(rust_file.read_bytes())
    for state in ("unchanged", "changed", "missing", "unavailable"):
        if state == "changed":
            source.write_bytes(b"updated")
        if state == "missing":
            source.rename(root / "moved.py")
        if state == "unavailable":
            source.write_bytes(b"\xff")
        rust_result = run("handoff-review", root, python_file)
        python_result = resume_checkpoint(root, "rust")
        assert rust_result["sources"][0]["state"] == state
        assert python_result["sources"] == rust_result["sources"]
        assert python_result["changed_sources"] == rust_result["changed_sources"]
        assert python_result["requires_review"] == (state != "unchanged")


def verify(base, vectors=False):
    verify_task_resume(base)
    verify_exchange(CLI)
    db = base / "notes.db"
    mem = Memory(db)
    mem.add("İstanbul ışıkları")
    assert run("notes", db, "ISTANBUL") == mem.search("ISTANBUL")
    run("note-add", db, "kaydetme", reject=True)
    assert run("note-add", db, "Türkçe", "--approve")["id"] == 2
    assert mem.get(2)["content"] == "Türkçe"
    backup = base / "notes.json"
    backup.write_text(json.dumps(run("notes-backup", db)), encoding="utf-8")
    assert Memory.read_import(backup) == [mem.get(1), mem.get(2)]
    mem.export(base / "python.json")
    new = base / "new.db"
    run("notes-restore", base / "python.json", new, "--approve")
    assert Memory(new).search() == mem.search()
    root = base / "workspace"
    root.mkdir()
    ws = Workspace(root)
    (root / "a.txt").write_bytes(b"\xef\xbb\xbfhello\r\n")
    snap = base / "rust.json"
    run("checkpoint", root, snap, "a.txt", "--approve")
    assert not restore_proposals(ws, snap)[0].diff
    legacy = create_checkpoint(ws, ["a.txt"], base / "python-snap.json")
    (root / "a.txt").write_bytes(b"external")
    assert run("checkpoint-review", root, legacy)[0]["state"] == "changed"
    assert ws.read("a.txt") == "external"
    (root / "memory").mkdir()
    (root / "memory/private.md").write_text("external")
    assert len(run("ranked", root, "external")) == 1
    request = dict(jsonrpc="2.0", id=1, method="tools/call",
                   params=dict(name="read_file", arguments=dict(path="memory/private.md")))
    assert run("mcp", root, data=json.dumps(request).encode()+b"\n")["result"]["isError"]
    for kind in ("mechanical", "local", "code", "review", "design", "research"):
        args = dict(kind=kind, codex="low", antigravity="available", urgent=True, shareable=True)
        response = run("handoff", data=json.dumps(dict(goal="test", **args)).encode())
        assert response["agent"] == plan(**args)[0]
    if vectors:
        verify_vectors(base, ws)
    verify_handoffs()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions before running verification")
    parser = argparse.ArgumentParser()
    parser.add_argument("--vectors", action="store_true")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--preview", action="store_true")
    selection.add_argument("--cli", type=Path)
    args = parser.parse_args()
    if args.preview:
        CLI = ROOT / "dist/EminHub-Studio/eminhub-cli.exe"
    elif args.cli:
        CLI = args.cli.resolve(strict=True)
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder), args.vectors)
    print("Python/Rust checks passed")
