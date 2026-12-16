import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.workspace import Workspace, lock_windows_parents


class WorkspaceIdentityTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows directory handles required")
    def test_windows_parent_cannot_be_renamed_while_locked(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            child = root / "child"
            child.mkdir()
            with lock_windows_parents(root, child):
                with self.assertRaises(OSError):
                    child.rename(root / "moved")
            child.rename(root / "moved")

    def test_opened_handle_must_match_reviewed_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "a.txt").write_text("safe", encoding="utf-8")
            workspace = Workspace(root)
            self.assertEqual(workspace.read("a.txt"), "safe")
            with patch("eminhub.workspace.opened_path", return_value=root / "other.txt"):
                with self.assertRaisesRegex(ValueError, "Opened file"):
                    workspace.read("a.txt")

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
