"""Core behavior checks using only the standard library."""
import tempfile
import unittest
from pathlib import Path
from eminhub.workspace import Workspace
from eminhub.chat import Chat
from eminhub.session import save_session, load_session
from eminhub.ollama import Ollama

class FakeProvider:
    def chat(self, model, messages):
        return "reply to " + messages[-1]["content"]

class CoreTests(unittest.TestCase):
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
            for path in ("../outside", ".git/config", ".env", "private.key"):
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
