from pathlib import Path
import tempfile
import unittest
from eminhub.checkpoint import create_checkpoint, restore_proposals
from eminhub.batch import apply_batch
from eminhub.workspace import Workspace


class CheckpointTests(unittest.TestCase):
    def test_journal_recovers_only_unchanged_batch_results(self):
        from eminhub.checkpoint import write_journal, review_journal
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            ws = Workspace(root)
            for name in ("a.txt", "b.txt"):
                (root / name).write_text("old", encoding="utf-8")
            proposals = [ws.propose(name, "new") for name in ("a.txt", "b.txt", "created.txt")]
            originals = {p.relative: ws.read_bytes(p.relative) for p in proposals}
            journal = Path(folder) / "journal.json"
            write_journal(ws, proposals, originals, journal)
            for p in proposals:
                ws.apply(p, approved=True)
            (root / "b.txt").write_text("external", encoding="utf-8")
            restore, manual = review_journal(ws, journal)
            self.assertEqual([p.relative for p in restore], ["a.txt"])
            self.assertEqual(manual, ["b.txt", "created.txt"])
            apply_batch(ws, restore, approved=True)
            self.assertEqual((root / "a.txt").read_text(encoding="utf-8"), "old")
            self.assertEqual((root / "b.txt").read_text(encoding="utf-8"), "external")

    def test_reviewed_restore_and_backup_protection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            file = root / "a.txt"
            file.write_text("original", encoding="utf-8")
            workspace = Workspace(root)
            backup = Path(folder) / "backup.json"
            create_checkpoint(workspace, ["a.txt"], backup)
            with self.assertRaises(FileExistsError):
                create_checkpoint(workspace, ["a.txt"], backup)
            with self.assertRaises(ValueError):
                create_checkpoint(workspace, ["a.txt"], root / "backup.json")
            file.write_text("changed", encoding="utf-8")
            proposals = restore_proposals(workspace, backup)
            with self.assertRaises(PermissionError):
                apply_batch(workspace, proposals)
            apply_batch(workspace, proposals, approved=True)
            self.assertEqual(file.read_text(encoding="utf-8"), "original")
