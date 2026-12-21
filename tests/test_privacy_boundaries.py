import hashlib
import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from eminhub import clone
from eminhub.chat import Chat
from eminhub.cli import main
from eminhub.session import save_session


class Provider:
    requests = []

    def __init__(self, *args):
        pass

    def models(self):
        return ["test"]

    def chat(self, model, messages):
        self.requests.append(messages)
        return "ok"


class PrivacyBoundaries(unittest.TestCase):
    def test_attachment_is_one_request_only_and_not_saved(self):
        provider = Provider()
        provider.requests = []
        chat = Chat("test", provider)
        chat.send("first", {"content": "PRIVATE_MARKER"})
        self.assertIn("PRIVATE_MARKER", json.dumps(provider.requests[0]))
        chat.send("second")
        self.assertNotIn("PRIVATE_MARKER", json.dumps(provider.requests[1]))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.json"
            save_session(path, chat)
            self.assertNotIn("PRIVATE_MARKER", path.read_text(encoding="utf-8"))

    def test_load_clears_pending_attachment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "note.txt").write_text("PRIVATE_MARKER", encoding="utf-8")
            session = root / "session.json"
            save_session(session, Chat("test", Provider()))
            Provider.requests = []
            with (patch("eminhub.cli.Ollama", Provider),
                  patch("sys.argv", ["eminhub", "chat", "--model", "test", "--root", folder]),
                  patch("builtins.input", side_effect=["/attach note.txt", "/load " + str(session), "hello", "/quit"]),
                  redirect_stdout(StringIO())):
                main()
            self.assertNotIn("PRIVATE_MARKER", json.dumps(Provider.requests))

    def test_doctor_preview_and_smoke_cli(self):
        output = StringIO()
        report = {"ok": True, "checks": [{"name": "workspace", "ok": True, "detail": "PRIVATE_MARKER"}]}
        with (patch("eminhub.cli.Ollama", Provider), patch("eminhub.doctor.diagnose", return_value=report),
              patch("sys.argv", ["eminhub", "doctor", "--share-preview"]), redirect_stdout(output)):
            main()
        self.assertNotIn("PRIVATE_MARKER", output.getvalue())
        with (patch("eminhub.cli.Ollama", Provider), patch("eminhub.smoke.live_smoke", return_value={"ok": True}),
              patch("sys.argv", ["eminhub", "smoke", "--model", "test"]), redirect_stdout(StringIO())):
            main()

    def test_public_snapshot_excludes_private_memory_and_detects_changes(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "root"
            root.mkdir()
            for name, raw in clone.files(repo, public_only=True).items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            clone.initialize_memory(root, True)
            clone.memory_proposal(root, "private-topic", "PRIVATE_MARKER", "reason", "apply", True)
            data, _, fingerprint = clone.share_snapshot(root)
            self.assertNotIn("memory/private-topic.md", data)
            self.assertNotIn(b"PRIVATE_MARKER", b"".join(data.values()))
            self.assertNotIn("PRIVATE_MARKER", json.dumps(clone.context_pack(root)))
            (root / "AGENTS.md").write_text("changed", encoding="utf-8")
            with self.assertRaises(ValueError):
                clone.export(root, Path(folder) / "out.zip", True, fingerprint)

    def test_incomplete_archive_never_creates_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.zip"
            data = {"AGENTS.md": b"text", "memory/index.md": clone.PUBLIC_INDEX, "assets/manifest.json": b"[]"}
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("manifest.json", json.dumps({k: hashlib.sha256(v).hexdigest() for k, v in data.items()}))
                for name, raw in data.items():
                    archive.writestr(name, raw)
            target = Path(folder) / "restored"
            with self.assertRaises(ValueError):
                clone.restore(path, target, True)
            self.assertFalse(target.exists())

    def test_automatic_retrieval_cannot_read_private_paths(self):
        from eminhub.knowledge import search, ranked_search, list_files
        from eminhub.mcp_server import respond
        from eminhub.workspace import Workspace
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("memory/topic.md", "hafiza/topic.md", "workspaces/agent/note.md", "assets/private/raw.md",
                         "assets/files/raw.txt", "assets/raw/notes.md", "public.md"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("needle", encoding="utf-8")
            ws = Workspace(root)
            self.assertEqual(len(search(ws, "needle")), 1)
            self.assertEqual(len(ranked_search(ws, "needle")), 1)
            self.assertEqual(len(list_files(ws)), 1)
            request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": "read_file", "arguments": {"path": "memory/topic.md"}}}
            self.assertTrue(respond(ws, json.dumps(request))["result"]["isError"])

    def test_memory_initialization_and_contract(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "root"
            root.mkdir()
            for name, raw in clone.files(repo, public_only=True).items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            clone.initialize_memory(root, True)
            self.assertTrue(clone.audit(root)["ok"])
            with self.assertRaises(ValueError):
                clone.initialize_memory(root, True)
            topic = root / "memory/identity.md"
            topic.write_text("# Broken\n", encoding="utf-8")
            self.assertFalse(clone.audit(root)["ok"])

    def test_memory_update_preserves_custom_sections(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, raw in clone.files(repo, public_only=True).items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            clone.initialize_memory(root, True)
            path = root / "memory/identity.md"
            with path.open("a", encoding="utf-8") as stream:
                stream.write("\n## Notes\nKeep this note.\n")
            clone.memory_proposal(root, "identity", "Updated", "Reason", "Apply", True)
            self.assertIn("Keep this note.", path.read_text(encoding="utf-8"))

    def test_shared_raw_assets_are_read_only(self):
        from eminhub.workspace import Workspace
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "assets/files").mkdir(parents=True)
            (root / "assets/files/raw.txt").write_text("original", encoding="utf-8")
            ws = Workspace(root)
            with self.assertRaises(PermissionError):
                ws.propose("assets/files/raw.txt", "changed")
