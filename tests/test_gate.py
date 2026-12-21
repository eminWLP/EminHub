"""Exercise gate selection and failure handling without running builds."""

from contextlib import redirect_stdout
import io
import subprocess
import unittest
from unittest.mock import patch

from scripts import gate


class GateTests(unittest.TestCase):
    def test_full_and_default_modes(self):
        def passed(name, command, cwd, timeout):
            self.assertGreater(timeout, 0)
            return gate.Result(name, "PASS", 0, "exit 0")

        with patch.object(gate, "rustfmt_command", return_value=["cargo", "fmt", "--check"]):
            with patch.object(gate, "run_step", side_effect=passed) as run:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(gate.main([]), 0)
                    self.assertEqual(run.call_count, 10)
                    fast = [c.args[1] for c in run.call_args_list]
                    self.assertIn([gate.sys.executable, "scripts/check_test_matrix.py"], fast)
                    self.assertIn([gate.sys.executable, "scripts/check_process_writes.py"], fast)
                    self.assertIn([gate.sys.executable, "scripts/check_portable.py"], fast)
                    splits = [cmd for cmd in fast if "scripts/check_benchmark_splits.py" in cmd]
                    self.assertEqual({cmd[2] for cmd in splits}, {"benchmarks/cases.json", "benchmarks/cases-expanded.json"})
                    run.reset_mock()
                    self.assertEqual(gate.main(["--fast"]), 0)
                    self.assertEqual([c.args[1] for c in run.call_args_list], fast)
                    run.reset_mock()
                    self.assertEqual(gate.main(["--full"]), 0)
                    self.assertEqual(run.call_count, 12)
                    full = [c.args[1] for c in run.call_args_list]
                    self.assertEqual(full[:len(fast)], fast)
                    self.assertIn([gate.sys.executable, "scripts/verify_rollback.py"], full)

    def test_failure_and_timeout_fail_gate(self):
        with patch.object(gate, "rustfmt_command", return_value=None):
            with patch.object(gate, "run_step", return_value=gate.Result("x", "TIMEOUT", 1, "limit")):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(gate.main(["--fast"]), 1)
        with patch.object(gate.subprocess, "Popen") as popen, patch.object(gate, "stop_process") as stop:
            popen.return_value.wait.side_effect = subprocess.TimeoutExpired("test", 1)
            with redirect_stdout(io.StringIO()):
                result = gate.run_step("test", ["test"], gate.ROOT, 1)
            self.assertEqual(result.status, "TIMEOUT")
            stop.assert_called_once()

    def test_rustfmt_fallback(self):
        def available(command):
            if command == ["rustup", "toolchain", "list"]:
                return "stable-x86_64-pc-windows-msvc"
            if command[:3] == ["rustup", "run", "stable-x86_64-pc-windows-msvc"]:
                return "available"
            return None

        with patch.object(gate, "probe", side_effect=available):
            self.assertEqual(
                gate.rustfmt_command(),
                ["rustup", "run", "stable-x86_64-pc-windows-msvc", "cargo", "fmt", "--check"],
            )
