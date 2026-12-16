"""Core behavior checks using only the standard library."""
import tempfile
import stat
import unittest
from dataclasses import replace
from pathlib import Path
from eminhub.workspace import Workspace
from eminhub.chat import Chat
from eminhub.session import save_session, load_session
from eminhub.ollama import Ollama
from eminhub.knowledge import search
from eminhub.memory import Memory

class FakeProvider:
    def chat(self, model, messages):
        return "reply to " + messages[-1]["content"]

class CoreTests(unittest.TestCase):
    def test_diff_marks_missing_final_newline(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "note.txt"
            file.write_text("before", encoding="utf-8")
            proposal = Workspace(directory).propose("note.txt", "after")
            self.assertIn("-before\n\\ No newline at end of file\n", proposal.diff)
            self.assertIn("+after\n\\ No newline at end of file\n", proposal.diff)

    def test_replacement_preserves_file_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "note.txt"
            file.write_text("old", encoding="utf-8")
            file.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP)
            before = stat.S_IMODE(file.stat().st_mode)
            workspace = Workspace(directory)
            workspace.apply(workspace.propose("note.txt", "new"), approved=True)
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), before)

    def test_read_only_file_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "note.txt"
            file.write_text("old", encoding="utf-8")
            file.chmod(stat.S_IRUSR)
            try:
                workspace = Workspace(directory)
                with self.assertRaises(PermissionError):
                    workspace.apply(workspace.propose("note.txt", "new"), approved=True)
                self.assertEqual(file.read_text(encoding="utf-8"), "old")
            finally:
                file.chmod(stat.S_IRUSR | stat.S_IWUSR)

    def test_chat_keeps_history_but_bounds_provider_request(self):
        class RecordingProvider:
            def __init__(self):
                self.requests = []

            def chat(self, model, messages):
                self.requests.append(messages)
                return "ok"

        provider = RecordingProvider()
        chat = Chat("local", provider)
        for _ in range(8):
            chat.send("x" * 8000)
        self.assertEqual(len(chat.messages), 16)
        self.assertLessEqual(sum(len(m["content"]) for m in provider.requests[-1]), 32000)
        with self.assertRaises(ValueError):
            chat.send("brief", {"content": "x" * 16000})
        self.assertEqual(len(chat.messages), 16)

    def test_memory_persists_and_removes_notes(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "notes.sqlite3"
            store = Memory(database)
            note_id = store.add("Straße")
            reopened = Memory(database)
            self.assertEqual(reopened.search("STRASSE")[0]["id"], note_id)
            self.assertTrue(reopened.remove(note_id))
            self.assertEqual(store.search(), [])

    def test_modified_proposal_cannot_be_applied(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "note.txt"
            file.write_text("original", encoding="utf-8")
            workspace = Workspace(directory)
            proposal = workspace.propose("note.txt", "reviewed")
            tampered = replace(proposal, replacement="unreviewed")
            with self.assertRaises(ValueError):
                workspace.apply(tampered, approved=True)
            self.assertEqual(file.read_text(encoding="utf-8"), "original")

    def test_search_skips_hidden_and_dependency_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "note.txt").write_text("needle", encoding="utf-8")
            for name in (".git", "node_modules"):
                (root / name).mkdir()
                (root / name / "hidden.txt").write_text("needle", encoding="utf-8")
            matches = search(Workspace(root), "needle")
            self.assertEqual([match["path"] for match in matches], ["note.txt"])

    def test_link_is_rejected_when_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "target.txt").write_text("data", encoding="utf-8")
            try:
                (root / "link.txt").symlink_to(root / "target.txt")
            except OSError:
                self.skipTest("Symbolic links are unavailable")
            with self.assertRaises(ValueError):
                Workspace(root).read("link.txt")

    def test_review_requires_approval_and_detects_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "note.txt"
            file.write_text("old", encoding="utf-8")
            workspace = Workspace(directory)
            proposal = workspace.propose("note.txt", "new")
            with self.assertRaises(PermissionError):
                workspace.apply(proposal)
            file.write_text("changed", encoding="utf-8")
            with self.assertRaises(ValueError):
                workspace.apply(proposal, approved=True)
            proposal = workspace.propose("note.txt", "new")
            workspace.apply(proposal, approved=True)
            self.assertEqual(file.read_text(encoding="utf-8"), "new")

    def test_paths_are_restricted(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(directory)
            for path in ("../outside", ".git/config", ".env", "private.key",
                         "CON.txt", "aux", "COM1.json", "folder. /note.txt"):
                with self.assertRaises(ValueError):
                    workspace.path(path)

    def test_session_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            chat = Chat("local", FakeProvider())
            self.assertEqual(chat.send("hello"), "reply to hello")
            path = Path(directory) / "session.json"
            save_session(path, chat)
            restored = load_session(path, FakeProvider())
            self.assertEqual(restored.messages, chat.messages)
            self.assertEqual(restored.model, "local")

    def test_remote_ollama_rejected(self):
        with self.assertRaises(ValueError):
            Ollama("https://example.com")

if __name__ == "__main__":
    unittest.main()
