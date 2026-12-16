import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.workspace import Workspace, lock_windows_parents, display_diff


class WorkspaceIdentityTests(unittest.TestCase):
    def test_editor_snapshot_rejects_external_change_before_review(self):
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(folder)
            file = ws.root / "a.txt"
            file.write_bytes(b"old\r\n")
            original = ws.read("a.txt")
            file.write_bytes(b"external\r\n")
            with self.assertRaisesRegex(ValueError, "changed since opening"):
                ws.propose_from_snapshot("a.txt", "edited", original)
            self.assertEqual(file.read_bytes(), b"external\r\n")

    @unittest.skipUnless(os.name == "nt", "Windows junctions required")
    def test_junction_substitution_after_review(self):
        import _winapi
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            child = root / "child"
            child.mkdir(parents=True)
            other = Path(folder) / "outside"
            other.mkdir()
            for target in (child, other):
                (target / "a.txt").write_text("old")
            ws = Workspace(root)
            proposal = ws.propose("child/a.txt", "new")
            child.rename(root / "original")
            try:
                _winapi.CreateJunction(str(other), str(child))
            except OSError as exc:
                self.skipTest(str(exc))
            try:
                with self.assertRaises(ValueError):
                    ws.apply(proposal, approved=True)
                self.assertEqual((other / "a.txt").read_text(), "old")
            finally:
                child.rmdir()

    def test_rejects_windows_device_aliases_and_control_characters(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Workspace(folder)
            for name in ("COM¹.txt", "LPT²", "CONIN$", "CON .txt", "bad\x00name", "bad?.txt"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    workspace.path(name)

    def test_review_escapes_terminal_and_bidi_controls(self):
        shown = display_diff("+abc\x1b[2J\rhidden\u202edef\r\n")
        self.assertNotIn("\x1b", shown)
        self.assertNotIn("\u202e", shown)
        self.assertIn("\\u001b", shown)
        self.assertIn("\\u000d", shown)
        self.assertTrue(shown.endswith("\n"))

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
            for name in (".npmrc", ".pypirc", ".netrc", ".git-credentials", ".kube/config",
                         ".docker/config.json", ".envrc", "keys/id_ed25519", "credentials.json",
                         "application_default_credentials.json", "service-account.json",
                         "terraform.tfstate", "terraform.tfstate.backup", ".terraform/state"):
                with self.subTest(name=name), self.assertRaises(ValueError):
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
