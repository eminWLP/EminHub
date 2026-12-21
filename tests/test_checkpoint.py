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

    def test_checksum_and_legacy_journal(self):
        import json
        from eminhub.checkpoint import write_journal, review_journal
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            ws = Workspace(root)
            original = b"\xef\xbb\xbfold\r\n"
            (root / "a.txt").write_bytes(original)
            proposal = ws.propose("a.txt", "new")
            journal = Path(folder) / "journal.json"
            write_journal(ws, [proposal], {"a.txt": original}, journal)
            ws.apply(proposal, approved=True)
            data = json.loads(journal.read_text(encoding="utf-8"))
            self.assertEqual(data["version"], 2)
            entry = data["entries"][0]
            for field in ("before", "path", "after_sha256"):
                previous = entry[field]
                entry[field] = "altered"
                journal.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "checksum"):
                    review_journal(ws, journal)
                entry[field] = previous
            data.pop("entries_sha256")
            data["version"] = 1
            journal.write_text(json.dumps(data), encoding="utf-8")
            restore, manual = review_journal(ws, journal)
            self.assertFalse(manual)
            self.assertEqual(restore[0].replacement.encode(), original)
            entry["after_sha256"] = "z" * 64
            journal.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Invalid recovery entry"):
                review_journal(ws, journal)
            self.assertEqual(ws.read_bytes("a.txt"), b"new")

    def test_ambiguous_and_nested_documents(self):
        from eminhub.checkpoint import review_journal
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "bad.json"
            for raw in ('{"version":1,"version":2}', '[' * 2000 + ']' * 2000):
                source.write_text(raw, encoding="utf-8")
                for reader in (review_journal, restore_proposals):
                    with self.assertRaises(ValueError):
                        reader(Workspace(Path(folder)), source)

class InterruptedBatchTests(unittest.TestCase):
    def test_review_after_interruption(self):
        from scripts.arsiv.soak_interruptions import cycle
        for index, expected in ((0, (0, 1)), (4, (3, 2)), (14, (4, 1)),
                                (21, (2, 1)), (25, (1, 0)), (29, (4, 1))):
            with self.subTest(index=index):
                self.assertEqual(cycle(index), expected)
