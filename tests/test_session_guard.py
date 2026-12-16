from pathlib import Path
import tempfile
import unittest

from eminhub.chat import Chat
from eminhub.session import SessionGuard, save_session, load_session


class SessionGuardTests(unittest.TestCase):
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
