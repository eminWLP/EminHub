from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.batch import propose_batch, apply_batch
from eminhub.workspace import Workspace


class BatchTests(unittest.TestCase):
    def test_interruption_leaves_restorable_originals(self):
        from eminhub.checkpoint import restore_proposals
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / "workspace"
            root.mkdir()
            recovery = base / "recovery"
            recovery.mkdir()
            (root / "a.txt").write_text("original", encoding="utf-8")
            workspace = Workspace(root)
            proposal = workspace.propose("a.txt", "changed")
            apply = workspace.apply
            def interrupt(proposal, **kwargs):
                apply(proposal, **kwargs)
                raise KeyboardInterrupt()
            with patch("eminhub.batch.tempfile.mkdtemp", return_value=str(recovery)):
                with patch.object(workspace, "apply", side_effect=interrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        apply_batch(workspace, [proposal], approved=True)
            self.assertEqual((root / "a.txt").read_text(encoding="utf-8"), "changed")
            restored = restore_proposals(workspace, recovery / "originals.json")
            apply_batch(workspace, restored, approved=True)
            self.assertEqual((root / "a.txt").read_text(encoding="utf-8"), "original")

    def test_failed_batch_restores_previous_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("a.txt", "b.txt"):
                (root / name).write_text(name, encoding="utf-8")
            workspace = Workspace(root)
            proposals = [workspace.propose(name, "new") for name in ("a.txt", "b.txt")]
            apply = workspace.apply
            def fail_second(proposal, **kwargs):
                if proposal.relative == "b.txt":
                    raise OSError("simulated failure")
                return apply(proposal, **kwargs)
            with patch.object(workspace, "apply", side_effect=fail_second):
                with self.assertRaisesRegex(RuntimeError, "restored.*a.txt"):
                    apply_batch(workspace, proposals, approved=True)
            self.assertEqual((root / "a.txt").read_text(encoding="utf-8"), "a.txt")

    def test_rollback_does_not_overwrite_concurrent_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("a.txt", "b.txt"):
                (root / name).write_text(name, encoding="utf-8")
            workspace = Workspace(root)
            proposals = [workspace.propose(name, "new") for name in ("a.txt", "b.txt")]
            apply = workspace.apply
            def fail_second(proposal, **kwargs):
                if proposal.relative == "b.txt":
                    (root / "a.txt").write_text("external", encoding="utf-8")
                    raise OSError("simulated failure")
                return apply(proposal, **kwargs)
            with patch.object(workspace, "apply", side_effect=fail_second):
                with self.assertRaisesRegex(RuntimeError, "review manually.*a.txt"):
                    apply_batch(workspace, proposals, approved=True)
            self.assertEqual((root / "a.txt").read_text(encoding="utf-8"), "external")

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
