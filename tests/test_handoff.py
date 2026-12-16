import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from eminhub.handoff import plan, preview
from eminhub.cli import main


class HandoffTests(unittest.TestCase):
    def test_local_checkpoint_detects_source_changes(self):
        from pathlib import Path
        import tempfile
        from eminhub.handoff import save_checkpoint, resume_checkpoint
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "source.py").write_text("original", encoding="utf-8")
            save_checkpoint(root, "task", "Fix bug", "code", paths=["source.py"], approved=True)
            self.assertFalse(resume_checkpoint(root, "task")["requires_review"])
            (root / "source.py").write_text("changed", encoding="utf-8")
            self.assertEqual(resume_checkpoint(root, "task")["changed_sources"], ["source.py"])
            with self.assertRaises(FileExistsError):
                save_checkpoint(root, "task", "Fix bug", "code", approved=True)

    def test_private_and_mechanical(self):
        self.assertEqual(plan("code", "available")[0], "local")
        self.assertEqual(plan("mechanical", "available", shareable=True)[0], "tools")

    def test_limits_and_priority(self):
        def choose(a, b, **kw):
            return plan("code", a, b, shareable=True, **kw)[0]
        self.assertEqual(choose("unknown", "exhausted"), "wait")
        self.assertEqual(choose("low", "exhausted"), "wait")
        self.assertEqual(choose("low", "exhausted", urgent=True), "codex")
        self.assertEqual(choose("exhausted", "available"), "antigravity")
        self.assertEqual(choose("available", "available", preferred="antigravity"), "antigravity")

    def test_rejects_sensitive_input(self):
        with self.assertRaises(ValueError):
            preview("work", "code", done="password=synthetic12345")

    def test_cli_offline(self):
        out = io.StringIO()
        with patch("sys.argv", ["eminhub", "handoff", "demo", "--kind", "research",
                                "--shareable", "--antigravity", "available", "--remaining", "TODO"]), \
                patch("eminhub.cli.Ollama", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError), \
                patch("subprocess.Popen", side_effect=AssertionError), redirect_stdout(out):
            main()
        self.assertIn("antigravity", out.getvalue())
        self.assertIn("TODO", out.getvalue())
