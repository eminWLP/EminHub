import os
from pathlib import Path
import tempfile
import unittest

from eminhub.workspace import Workspace


class WorkspaceIdentityTests(unittest.TestCase):
    def test_credential_files_are_protected(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Workspace(folder)
            for name in (".npmrc", ".pypirc", ".netrc", ".git-credentials", ".kube/config"):
                with self.assertRaises(ValueError):
                    workspace.path(name)

    def test_hardlinks_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            source = Path(folder) / "private.txt"
            source.write_text("private", encoding="utf-8")
            try:
                os.link(source, root / "linked.txt")
            except OSError as exc:
                self.skipTest(str(exc))
            with self.assertRaises(ValueError):
                Workspace(root).read("linked.txt")
