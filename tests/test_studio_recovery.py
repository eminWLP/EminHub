import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from scripts import verify_studio_recovery as recovery


class RecoveryStartupTests(unittest.TestCase):
    def test_automation_environment_discards_webview_overrides(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            recovery.os.environ, {"WEBVIEW2_USER_DATA_FOLDER": "other",
                                   "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": "other"}
        ):
            base = Path(tmp)
            env = recovery.automation_environment(base)
            self.assertFalse(any(key.upper().startswith("WEBVIEW2_") for key in env))
            self.assertEqual(env["LOCALAPPDATA"], str(base))
            self.assertTrue(Path(env["TEMP"]).is_dir())

    def test_active_port_waits_for_complete_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            active = profile / "EBWebView/DevToolsActivePort"
            active.parent.mkdir()
            for content in ("", "not-a-port", "0", "65536", "491", "49152\n"):
                active.write_text(content, encoding="utf-8")
                self.assertIsNone(recovery.active_port(profile))
            active.write_text("49152\n/devtools/browser/id", encoding="utf-8")
            self.assertEqual(recovery.active_port(profile), 49152)

    def test_only_local_page_targets_are_selected(self):
        targets = [
            {"type": "browser", "webSocketDebuggerUrl": "ws://127.0.0.1:1234/devtools/browser/x"},
            {"type": "page", "webSocketDebuggerUrl": "ws://example.org:1234/devtools/page/x"},
            {"type": "page", "webSocketDebuggerUrl": "ws://127.0.0.1:9999/devtools/page/x"},
            {"type": "page", "webSocketDebuggerUrl": "ws://127.0.0.1:1234/devtools/page/ok"},
        ]
        self.assertEqual(recovery.page_paths(targets, 1234), ["/devtools/page/ok"])

    def test_wait_retries_until_application_page_is_ready(self):
        clock = [0.0]
        app = Mock()
        app.poll.return_value = None

        def wait(timeout):
            clock[0] += timeout
            raise subprocess.TimeoutExpired("EminHub", timeout)

        app.wait.side_effect = wait
        targets = [{"type": "page", "webSocketDebuggerUrl": "ws://127.0.0.1:1234/devtools/page/ok"}]
        http = Mock()
        http.open.side_effect = lambda *args, **kwargs: io.BytesIO(json.dumps(targets).encode())
        pending, ready = Mock(), Mock()
        details = {}
        with patch.object(recovery.time, "monotonic", side_effect=lambda: clock[0]), \
             patch.object(recovery, "active_port", side_effect=[None, 1234, 1234, 1234]), \
             patch.object(recovery, "HTTP", http), \
             patch.object(recovery, "connect_websocket", side_effect=[OSError("starting"), pending, ready]), \
             patch.object(recovery, "evaluate", side_effect=[False, {"state": "undefined"}, True]):
            self.assertIs(recovery.wait_for_webview(app, Path("unused"), details, timeout=5), ready)
        pending.close.assert_called_once()
        ready.settimeout.assert_called_once_with(10)
        self.assertEqual(details["port"], 1234)

    def test_early_process_exit_is_reported(self):
        app = Mock()
        app.poll.return_value = 23
        with self.assertRaisesRegex(RuntimeError, "exited.*23"):
            recovery.wait_for_webview(app, Path("unused"), {}, timeout=5)
        app.wait.assert_not_called()

    def test_endpoint_timeout_retains_diagnostics(self):
        clock = [0.0]
        app = Mock()
        app.poll.return_value = None

        def wait(timeout):
            clock[0] += timeout
            raise subprocess.TimeoutExpired("EminHub", timeout)

        app.wait.side_effect = wait
        http = Mock()
        http.open.side_effect = OSError("connection refused")
        details = {}
        with patch.object(recovery.time, "monotonic", side_effect=lambda: clock[0]), \
             patch.object(recovery, "active_port", return_value=1234), \
             patch.object(recovery, "HTTP", http):
            with self.assertRaisesRegex(RuntimeError, "Timed out"):
                recovery.wait_for_webview(app, Path("unused"), details, timeout=1)
        self.assertEqual(details["port"], 1234)
        self.assertIn("connection refused", details["stage"])
