import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from eminhub.handoff import plan, preview
from eminhub.cli import main


class HandoffTests(unittest.TestCase):
    def test_checkpoint_rejects_ambiguous_and_private_sources(self):
        import json
        from pathlib import Path
        import tempfile
        from eminhub.handoff import save_checkpoint, resume_checkpoint
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for paths in (["a.py", "A.py"], ["src/a.py", "src\\a.py"], ["memory/item.md"],
                          ["../outside.py"], ["assets/raw/video.md"], ["secrets.json"],
                          ["src/token=synthetic_secret.md"], ["private/a.txt"], ["photo.png"],
                          ["CON.txt"], ["COM¹.md"], ["con .py"]):
                with self.subTest(paths=paths), self.assertRaises(ValueError):
                    save_checkpoint(root, "bad", "Check", "code", paths=paths)
            source = root / "item.md"
            source.write_bytes(b"synthetic")
            data = save_checkpoint(root, "test", "Check", "code", paths=["item.md"], approved=True)
            file = root / "workspaces/handoffs/test.json"
            for raw in (b"\xff", b"abc\0def"):
                source.write_bytes(raw)
                self.assertEqual(resume_checkpoint(root, "test")["sources"][0]["state"], "unavailable")
                with self.assertRaises(ValueError):
                    save_checkpoint(root, "bad", "Check", "code", paths=["item.md"])
            for malformed in (dict(data, created=123), dict(data, created="ok\n"),
                              dict(data, sources={"memory/item.md": "0" * 64})):
                file.write_text(json.dumps(malformed), encoding="utf-8")
                with self.assertRaises(ValueError):
                    resume_checkpoint(root, "test")
            file.write_text('{"sources":{},' + json.dumps(data)[1:], encoding="utf-8")
            with self.assertRaises(ValueError):
                resume_checkpoint(root, "test")

    def test_local_checkpoint_detects_source_changes(self):
        from pathlib import Path
        import tempfile
        from eminhub.handoff import save_checkpoint, resume_checkpoint
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            paths = ["blocked.py", "gone.py", "source.py", "stable.py"]
            for name in paths:
                (root / name).write_text("original", encoding="utf-8")
            save_checkpoint(root, "task", "Fix bug", "code", paths=paths[::-1], approved=True)
            self.assertFalse(resume_checkpoint(root, "task")["requires_review"])
            (root / "source.py").write_text("changed", encoding="utf-8")
            self.assertEqual(resume_checkpoint(root, "task")["changed_sources"], ["source.py"])
            (root / "blocked.py").rename(root / "moved.py")
            (root / "blocked.py").mkdir()
            (root / "gone.py").rename(root / "archived.py")
            review = resume_checkpoint(root, "task")
            self.assertTrue(review["requires_review"])
            self.assertEqual(review["changed_sources"], paths[:3])
            self.assertEqual(review["sources"], [
                {"path": name, "state": state} for name, state in
                zip(paths, ["unavailable", "missing", "changed", "unchanged"])
            ])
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
        for name in ("goal", "done", "remaining", "check"):
            for text in ('{"password":"synthetic_example"}', "Authorization: Bearer synthetic_example",
                         "export SERVICE_API_KEY=synthetic_example", "şifre=synthetic_example"):
                with self.subTest(name=name, text=text), self.assertRaises(ValueError):
                    preview(kind="code", **{"goal": "work", name: text})
        self.assertIn("Parola", preview("Parola alanına hata mesajı ekle.", "code"))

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
