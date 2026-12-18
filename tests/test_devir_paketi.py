import io
import json
import subprocess
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from scripts import devir_paketi as dp


class HandoffTests(unittest.TestCase):
    def test_private_paths_are_omitted_before_stat(self):
        paths = [".env.test", "src/.env", "memory/note.md", "hafiza/dizin.md",
                 "src/private/x.py", "desktop/target/debug.js", "tests/id_demo.py"]
        raw = b"".join(b"?? " + p.encode() + b"\0" for p in paths) + b" M desktop/src/app.js\0"
        with patch.object(dp, "git", side_effect=[b"review", b"a"*40, raw, b"1 file changed"]) as git, \
                patch.object(dp, "regular") as read:
            result = dp.packet(dp.ROOT, "opencode")
            self.assertEqual(result["status"], [" M desktop/src/app.js"])
            self.assertIn("arayuz-kalite", result["skills"])
            read.assert_called_once_with(dp.ROOT, "desktop/src/app.js")
            self.assertNotIn("memory", str(git.call_args))

    def test_secret_names_stop_without_echo(self):
        marker = b"gh" + b"p_" + b"x"*36
        for output in ([marker], [b"review", b"a"*40, b"?? src/"+marker+b".py\0"]):
            with patch.object(dp, "git", side_effect=output), patch("sys.argv", ["devir"]), \
                    redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                self.assertEqual(dp.main(), 2)
                self.assertEqual(out.getvalue(), "")
                self.assertNotIn(marker.decode(), err.getvalue())

    def test_no_unfiltered_diff_when_only_untracked(self):
        with patch.object(dp, "git", side_effect=[b"dev", b"b"*40, b"?? README.md\0"]):
            self.assertIsNone(dp.packet(dp.ROOT, "antigravity")["diff_stat"])

    def test_verification_reports_only_counts(self):
        with patch("sys.argv", ["devir", "--kontrol"]), patch.object(dp, "git",
                side_effect=[b"review", b"a" * 40, b""]), patch.object(
                dp.subprocess, "run") as run, redirect_stdout(io.StringIO()) as out:
            run.return_value.stdout = b"ignored detail\nOK unittest: 7 test, 2 skipped"
            self.assertEqual(dp.main(), 0)
            packet = json.loads(out.getvalue())
            self.assertEqual(packet["verification"], dict(exit=0, tests=7, skipped=2))
            self.assertNotIn("ignored detail", out.getvalue())

    def test_failed_check_prevents_output(self):
        with patch("sys.argv", ["devir", "--kontrol"]), patch.object(
                dp.subprocess, "run", side_effect=subprocess.CalledProcessError(2, "check")), \
                redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(dp.main(), 2)
            self.assertFalse(out.getvalue())
