from pathlib import Path
import tempfile
import unittest

from eminhub.context import file_context
from eminhub.workspace import Workspace


class FileContextTests(unittest.TestCase):
    def test_multiple_files_and_limits(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.txt").write_text("alpha", encoding="utf-8")
            (root / "b.txt").write_text("beta", encoding="utf-8")
            (root / "large.txt").write_text("x" * 17000, encoding="utf-8")
            workspace = Workspace(root)
            self.assertEqual([f["content"] for f in file_context(workspace, ["a.txt", "b.txt"])["files"]],
                             ["alpha", "beta"])
            for paths in (["../outside"], ["a.txt", "a.txt"], ["large.txt"], []):
                with self.assertRaises(ValueError):
                    file_context(workspace, paths)
