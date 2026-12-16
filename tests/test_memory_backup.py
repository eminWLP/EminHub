from pathlib import Path
import os
from contextlib import closing
import sqlite3
import tempfile
import unittest

from eminhub.memory import Memory


class MemoryBackupTests(unittest.TestCase):
    def test_review_detects_changed_backup_and_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = Memory(root / "source.sqlite3")
            target = Memory(root / "target.sqlite3")
            backup = root / "notes.json"
            source.add("one")
            source.export(backup)
            token = target.preview_import(backup, reviewed=True)["snapshot"]
            source.add("two")
            source.export(backup)
            with self.assertRaisesRegex(ValueError, "changed"):
                target.import_file(backup, expected_snapshot=token)
            token = target.preview_import(backup, reviewed=True)["snapshot"]
            target.add("other")
            with self.assertRaisesRegex(ValueError, "changed"):
                target.import_file(backup, expected_snapshot=token, copy_conflicts=True)
            self.assertEqual(len(target.search()), 1)

    def test_same_text_conflicts_keep_distinct_source_ids_after_reopen(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "notes.sqlite3"
            store = Memory(database)
            store.add("first")
            store.add("second")
            source = Path(folder) / "incoming.json"
            source.write_text(json.dumps({"version": 1, "notes": [
                {"id": i, "content": "same", "created_at": "2026-12-16"} for i in (1, 2)]}))
            self.assertEqual(store.import_file(source, copy_conflicts=True), 2)
            reopened = Memory(database)
            self.assertEqual(reopened.import_file(source, copy_conflicts=True), 0)
            self.assertEqual(len(reopened.search("same")), 2)

    def test_streaming_limit_preserves_previous_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Memory(Path(folder) / "notes.sqlite3")
            target = Path(folder) / "notes.json"
            target.write_bytes(b"keep")
            for _ in range(43):
                store.add("x" * 100000)
            with self.assertRaisesRegex(ValueError, "4 MiB"):
                store.export(target)
            self.assertEqual(target.read_bytes(), b"keep")

    def test_preview_reports_conflicts_without_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = Memory(root / "source.sqlite3")
            source.add("original")
            source.add("new")
            backup = root / "notes.json"
            source.export(backup)
            target = Memory(root / "target.sqlite3")
            target.add("different")
            preview = target.preview_import(backup)
            self.assertEqual(preview, {"new": 1, "unchanged": 0, "conflicts": [1]})
            self.assertEqual(len(target.search()), 1)
            with self.assertRaisesRegex(ValueError, "conflict"):
                target.import_file(backup)
            self.assertEqual(len(target.search()), 1)
    def test_unrelated_database_is_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "other.sqlite3"
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("CREATE TABLE records (value TEXT)")
                db.execute("INSERT INTO records VALUES ('keep')")
            before = database.read_bytes()
            with self.assertRaises(ValueError):
                Memory(database)
            self.assertEqual(database.read_bytes(), before)

    def test_incompatible_notes_and_triggers_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "notes.sqlite3"
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, content TEXT)")
            with self.assertRaises(ValueError):
                Memory(database)
            database = Path(folder) / "trigger.sqlite3"
            Memory(database)
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("CREATE TRIGGER unexpected AFTER INSERT ON notes BEGIN SELECT 1; END")
            with self.assertRaises(ValueError):
                Memory(database)

    def test_non_sqlite_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "other.txt"
            database.write_text("keep this", encoding="utf-8")
            with self.assertRaises(ValueError):
                Memory(database)
            self.assertEqual(database.read_text(encoding="utf-8"), "keep this")

    def test_export_import_idempotent_and_conflict_is_atomic(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = Memory(root / "source.sqlite3")
            source.add("First note")
            source.add("Second note")
            backup = root / "backup.json"
            self.assertEqual(source.export(backup), 2)
            restored = Memory(root / "restored.sqlite3")
            self.assertEqual(restored.import_file(backup), 2)
            self.assertEqual(restored.import_file(backup), 0)
            self.assertEqual([n["content"] for n in restored.search()],
                             ["Second note", "First note"])
            conflicting = Memory(root / "conflict.sqlite3")
            with closing(sqlite3.connect(root / "conflict.sqlite3")) as connection, connection:
                connection.execute("INSERT INTO notes(id,content) VALUES (2,'Other content')")
            with self.assertRaises(ValueError):
                conflicting.import_file(backup)
            self.assertEqual(len(conflicting.search()), 1)
            self.assertEqual(conflicting.search()[0]["id"], 2)

    def test_invalid_backup_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            backup = root / "invalid.json"
            backup.write_text('{"version":1,"notes":[{"id":true,"content":"x","created_at":"now"}]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                Memory(root / "notes.sqlite3").import_file(backup)

    def test_export_cannot_overwrite_database(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "notes.sqlite3"
            store = Memory(database)
            store.add("Keep this")
            with self.assertRaises(ValueError):
                store.export(database)
            self.assertEqual(store.search()[0]["content"], "Keep this")
            alias = Path(folder) / "alias.json"
            try:
                os.link(database, alias)
            except OSError:
                return
            with self.assertRaises(ValueError):
                store.export(alias)
            self.assertEqual(store.search()[0]["content"], "Keep this")

class ConflictCopyTests(unittest.TestCase):
    def test_copy_is_explicit_and_repeatable(self):
        import json
        import tempfile
        from pathlib import Path
        from eminhub.memory import Memory
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            memory = Memory(root / "notes.sqlite3")
            memory.add("original")
            source = root / "notes.json"
            source.write_text(json.dumps({"version": 1, "notes": [
                {"id": 1, "content": "incoming", "created_at": "2026-01-01"},
                {"id": 2, "content": "another", "created_at": "2026-01-02"}
            ]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                memory.import_file(source)
            self.assertEqual(len(memory.search()), 1)
            self.assertEqual(memory.import_file(source, copy_conflicts=True), 2)
            self.assertEqual(memory.import_file(source, copy_conflicts=True), 0)
            self.assertEqual({n["content"] for n in memory.search()}, {"original", "incoming", "another"})
