from pathlib import Path
import tempfile
import unittest

from eminhub.batch import propose_batch, apply_batch
from eminhub.workspace import Workspace


class BatchTests(unittest.TestCase):
    def test_batch_preflight_and_approval(self):
        class Provider:
            def chat(self, model, messages):
                return "replacement"

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.txt").write_text("a", encoding="utf-8")
            (root / "b.txt").write_text("b", encoding="utf-8")
            workspace = Workspace(root)
            proposals = propose_batch(workspace, Provider(), "local", ["a.txt", "b.txt"], "Improve")
            with self.assertRaises(PermissionError):
                apply_batch(workspace, proposals)
            (root / "b.txt").write_text("changed", encoding="utf-8")
            with self.assertRaises(ValueError):
                apply_batch(workspace, proposals, approved=True)
            self.assertEqual((root / "a.txt").read_text(encoding="utf-8"), "a")
            proposals = propose_batch(workspace, Provider(), "local", ["a.txt", "b.txt"], "Improve")
            self.assertEqual(apply_batch(workspace, proposals, approved=True), ["a.txt", "b.txt"])
