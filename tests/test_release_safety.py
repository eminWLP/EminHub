import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eminhub.batch import apply_batch
from eminhub.knowledge import list_files, ranked_search, search
from eminhub.mcp_server import respond
from eminhub.workspace import Workspace
from eminhub.doctor import diagnose


class ReleaseSafety(unittest.TestCase):
    def test_mcp_limits_and_hidden_credentials(self):
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(folder)
            (ws.root / "credentials.json").write_text("private")
            (ws.root / "public.txt").write_text("visible")
            self.assertEqual([r["path"] for r in list_files(ws)], ["public.txt"])
            for find in (ranked_search, search):
                self.assertEqual(find(ws, "private"), [])
            for name in ("search_files", "ranked_search"):
                for length in (4096, 4097):
                    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                               "params": {"name": name, "arguments": {"query": "x" * length}}}
                    with patch.object(ws, "read", wraps=ws.read) as read:
                        result = respond(ws, json.dumps(request))["result"]
                        self.assertEqual(bool(result.get("isError")), length > 4096)
                        if length > 4096:
                            read.assert_not_called()

    def test_offline_server_does_not_suggest_download(self):
        from unittest.mock import Mock
        provider = Mock()
        provider.models.side_effect = RuntimeError("offline")
        self.assertFalse(any("pull" in step for step in diagnose(provider)["next_steps"]))

    def test_edit_during_rollback_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(folder)
            for name in ("a.txt", "b.txt"):
                (ws.root / name).write_text("old")
            proposals = [ws.propose(name, "new") for name in ("a.txt", "b.txt")]
            apply, propose = ws.apply, ws.propose

            def write(item, **kwargs):
                if item.relative == "b.txt":
                    raise OSError("disk full")
                apply(item, **kwargs)

            def review(name, value):
                if value == "old":
                    (ws.root / name).write_text("external")
                return propose(name, value)

            with patch.object(ws, "apply", write), patch.object(ws, "propose", review):
                with self.assertRaisesRegex(RuntimeError, "review manually.*a.txt"):
                    apply_batch(ws, proposals, approved=True)
            self.assertEqual(ws.read("a.txt"), "external")
