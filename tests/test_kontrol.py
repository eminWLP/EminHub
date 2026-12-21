import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from scripts import kontrol


class ControlTests(unittest.TestCase):
    def test_denied_paths_stop_before_content_access(self):
        for name in (b".env", b"nested/.env.local", b".ssh/id_ed25519", b"hafiza/karar.md"):
            entry = b"100644 " + b"0" * 40 + b" 0\t" + name + b"\0"
            with patch.object(kontrol, "git", return_value=entry) as git, \
                    patch.object(kontrol, "regular") as read:
                with self.assertRaises(ValueError):
                    kontrol.scan(Path("."))
                read.assert_not_called()
                self.assertEqual(git.call_count, 1)

    def test_oversized_map_blocks_tests(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()):
            root = Path(folder)
            (root / "AGENTS.md").write_bytes(b"x" * 2049)
            with patch.object(kontrol, "tests") as tests:
                self.assertEqual(kontrol.main(root), 2)
                tests.assert_not_called()

    def test_staged_marker_is_blocked_without_echo(self):
        entry = b"100644 " + b"0" * 40 + b" 0\tfile.txt\0"
        marker = b"gh" + b"p_" + b"x" * 36
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()) as output:
            root = Path(folder)
            (root / "file.txt").write_bytes(b"clean")
            with patch.object(kontrol, "contract"), patch.object(
                    kontrol, "git", side_effect=[entry, b"40", marker]):
                self.assertEqual(kontrol.main(root), 2)
            self.assertNotIn(marker.decode(), output.getvalue())

    def test_failed_suite_returns_two(self):
        with patch.object(kontrol, "contract"), patch.object(kontrol, "scan"), \
                patch.object(kontrol.subprocess, "run") as run, redirect_stderr(io.StringIO()):
            run.return_value.returncode = 1
            run.return_value.stderr = b"Ran 1 test in 0.01s\nFAILED"
            with patch.dict(kontrol.os.environ, {"GIT_INDEX_FILE": "review", "GIT_DIR": "review"}):
                self.assertEqual(kontrol.main(), 2)
            env = run.call_args.kwargs["env"]
            self.assertNotIn("GIT_DIR", env)
            self.assertNotIn("GIT_INDEX_FILE", env)
