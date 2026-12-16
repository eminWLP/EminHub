from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.chat import Chat
from eminhub.session import save_session, load_session


class SessionSafetyTests(unittest.TestCase):
    def test_save_rejects_sessions_that_cannot_be_loaded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.json"
            chat = Chat("local", object())
            chat.messages = [{"role": "system", "content": "unexpected"}]
            with self.assertRaises(ValueError):
                save_session(path, chat)
            self.assertFalse(path.exists())

    def test_rejects_unexpected_message_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.json"
            path.write_text('{"version":1,"model":"local","messages":[{"role":"user","content":"hi","tool_calls":["unexpected"]}]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_session(path, object())

    def test_failed_replace_preserves_existing_session(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.json"
            path.write_text("original", encoding="utf-8")
            with patch("eminhub.session.os.replace", side_effect=OSError("disk error")):
                with self.assertRaises(OSError):
                    save_session(path, Chat("local", object()))
            self.assertEqual(path.read_text(encoding="utf-8"), "original")
            self.assertEqual(list(Path(folder).iterdir()), [path])
