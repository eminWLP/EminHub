from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.chat import Chat
from eminhub.session import SessionGuard, save_session, load_session, session_lock, find_sessions


class SessionGuardTests(unittest.TestCase):
    def test_load_binds_fingerprint_to_loaded_content(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "chat.json"
            chat = Chat("local")
            chat.messages = [{"role": "user", "content": "first"}]
            save_session(path, chat)
            guard = SessionGuard(path)
            chat.messages[0]["content"] = "second"
            save_session(path, chat)
            loaded = guard.load(None)
            self.assertEqual(loaded.messages[0]["content"], "second")
            guard.save(loaded)
            chat.messages[0]["content"] = "third"
            save_session(path, chat)
            with self.assertRaisesRegex(ValueError, "changed externally"):
                guard.save(loaded)
    def test_lock_handle_path_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "chat.json"
            with patch("eminhub.workspace.opened_path", return_value=Path(folder) / "other"):
                with self.assertRaisesRegex(ValueError, "Invalid session lock"):
                    with session_lock(path):
                        self.fail("Unexpected lock")

    def test_find_sessions_skips_unrelated_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            chat = Chat("local")
            chat.messages = [{"role": "user", "content": "İstanbul notları"}]
            save_session(root / "chat.json", chat)
            (root / "other.json").write_text('{"other":true}', encoding="utf-8")
            report = find_sessions(root, "istanbul")
            self.assertEqual(len(report["results"]), 1)
            self.assertEqual(Path(report["results"][0]["path"]).name, "chat.json")
            with self.assertRaises(ValueError):
                find_sessions(root, " ")

    def test_concurrent_save_is_rejected_while_locked(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "chat.json"
            guard = SessionGuard(path)
            with session_lock(path):
                with self.assertRaisesRegex(ValueError, "another process"):
                    guard.save(Chat("local"))
            guard.save(Chat("local"))
            self.assertTrue(path.is_file())

    def test_external_update_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "chat.json"
            chat = Chat("local")
            guard = SessionGuard(path)
            guard.save(chat)
            chat.messages = [{"role": "user", "content": "external"}]
            save_session(path, chat)
            chat.messages = []
            with self.assertRaisesRegex(ValueError, "changed externally"):
                guard.save(chat)
            self.assertEqual(load_session(path, None).messages[0]["content"], "external")

    def test_own_saves_and_external_deletion(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "chat.json"
            guard = SessionGuard(path)
            chat = Chat("local")
            guard.save(chat)
            guard.save(chat)
            path.unlink()
            with self.assertRaises(ValueError):
                guard.save(chat)
