import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from eminhub.backup import create_backup, restore_backup, inspect_backup
from eminhub.chat import Chat
from eminhub.memory import Memory
from eminhub.session import save_session, load_session


class PortableBackupTests(unittest.TestCase):
    def test_rejects_unsupported_compression(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "bad.zip"
            with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_BZIP2) as out:
                out.writestr("session.json", "{}")
                out.writestr("manifest.json", "{}")
            with self.assertRaisesRegex(ValueError, "Invalid backup entries"):
                restore_backup(archive, Path(folder) / "target")

    def test_round_trip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            session = root / "chat.json"
            chat = Chat("local")
            chat.messages = [{"role": "user", "content": "hello"}]
            save_session(session, chat)
            notes = root / "notes.sqlite3"
            Memory(notes).add("keep")
            archive = root / "backup.zip"
            self.assertEqual(create_backup(archive, session=session, notes=notes),
                             ["notes.json", "session.json"])
            self.assertEqual(inspect_backup(archive), {"version": 1, "files": ["notes.json", "session.json"],
                                                       "messages": 1, "notes": 1})
            with self.assertRaises(FileExistsError):
                create_backup(archive, session=session)
            target = root / "restored"
            restore_backup(archive, target)
            self.assertEqual(load_session(target / "session.json", None).model, "local")
            restored = Memory(root / "new.sqlite3")
            restored.import_file(target / "notes.json")
            self.assertEqual(restored.search()[0]["content"], "keep")
            with self.assertRaises(FileExistsError):
                restore_backup(archive, target)

    def test_rejects_path_traversal_and_bad_checksum(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            archive = root / "bad.zip"
            for name in ("../escape", "session.json"):
                with zipfile.ZipFile(archive, "w") as out:
                    out.writestr(name, "{}")
                    out.writestr("manifest.json", json.dumps({"version": 1, "files": {}}))
                with self.assertRaises(ValueError):
                    restore_backup(archive, root / "target")
                self.assertFalse((root / "target").exists())
