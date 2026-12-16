from pathlib import Path
import tempfile
import unittest
from eminhub.checkpoint import create_checkpoint, restore_proposals
from eminhub.batch import apply_batch
from eminhub.workspace import Workspace


class CheckpointTests(unittest.TestCase):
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
