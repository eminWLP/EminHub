from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.cli import main


class CliEditTests(unittest.TestCase):
    def test_requires_reviewed_confirmation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            target = root / "note.txt"
            target.write_text("old\n", encoding="utf-8")
            source = Path(folder) / "replacement.txt"
            source.write_text("new\n", encoding="utf-8")
            args = ["eminhub", "edit", "--root", str(root), "--path", "note.txt",
                    "--from-file", str(source)]
            with patch("sys.argv", args), patch("builtins.input", return_value="no"), redirect_stdout(StringIO()):
                main()
            self.assertEqual(target.read_text(encoding="utf-8"), "old\n")
            with patch("sys.argv", args), patch("builtins.input", return_value="APPLY"), redirect_stdout(StringIO()):
                main()
            self.assertEqual(target.read_text(encoding="utf-8"), "new\n")

    def test_dry_run_does_not_prompt(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "new.txt"
            source.write_text("content", encoding="utf-8")
            with patch("sys.argv", ["eminhub", "edit", "--root", str(root),
                                     "--path", "result.txt", "--from-file", str(source), "--dry-run"]), \
                    patch("builtins.input", side_effect=AssertionError("prompted")), redirect_stdout(StringIO()):
                main()
            self.assertFalse((root / "result.txt").exists())
