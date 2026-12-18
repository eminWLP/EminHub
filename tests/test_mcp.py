import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.mcp_server import respond
from eminhub.knowledge import list_files, ranked_search, search
from eminhub.workspace import Workspace


class McpTests(unittest.TestCase):
    def test_credential_named_files_are_not_available_to_automatic_tools(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            names = ("credentials.json", "secrets.yaml", "api-keys.txt", "access_token.txt", "private-key.txt")
            for name in names:
                (root / name).write_text("synthetic needle", encoding="utf-8")
            (root / "public.txt").write_text("synthetic needle", encoding="utf-8")
            workspace = Workspace(root)
            self.assertEqual([item["path"] for item in list_files(workspace)], ["public.txt"])
            for operation in (search, ranked_search):
                self.assertEqual([item["path"] for item in operation(workspace, "needle")], ["public.txt"])
            for name in names:
                request = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                      "params": {"name": "read_file", "arguments": {"path": name}}})
                self.assertTrue(respond(workspace, request)["result"]["isError"])

    def test_tool_errors_do_not_disclose_local_paths_or_file_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Workspace(folder)
            request = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                  "params": {"name": "read_file", "arguments": {"path": "note.txt"}}})
            errors = (FileNotFoundError(2, "missing", "LOCAL_PATH_MARKER"),
                      PermissionError(13, "denied", "LOCAL_PATH_MARKER"),
                      OSError(5, "failed", "LOCAL_PATH_MARKER"),
                      UnicodeDecodeError("utf-8", b"\xff", 0, 1, "PRIVATE_MARKER"))
            for error in errors:
                with self.subTest(error=type(error).__name__), patch.object(workspace, "read", side_effect=error):
                    result = respond(workspace, request)["result"]
                    self.assertTrue(result["isError"])
                    self.assertNotIn("MARKER", json.dumps(result))

    def test_protocol_and_tool_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Workspace(folder)
            (Path(folder) / "note.txt").write_text("hello", encoding="utf-8")

            def call(method, params=None):
                request = {"jsonrpc": "2.0", "id": 1, "method": method}
                if params is not None:
                    request["params"] = params
                return respond(workspace, json.dumps(request))

            self.assertIn("tools", call("tools/list")["result"])
            result = call("tools/call", {"name": "read_file", "arguments": {"path": "note.txt"}})
            self.assertEqual(result["result"]["content"][0]["text"], "hello")
            denied = call("tools/call", {"name": "read_file", "arguments": {"path": "../secret"}})
            self.assertTrue(denied["result"]["isError"])
            self.assertEqual(call("unknown")["error"]["code"], -32601)
            self.assertEqual(call("ping", [1])["error"]["code"], -32602)
            self.assertEqual(call("ping", [])["error"]["code"], -32602)
            self.assertTrue(call("tools/call", {"name": "read_file", "arguments": []})["result"]["isError"])
            self.assertTrue(call("tools/call", {"name": "search_files", "arguments": {
                "query": "hello", "limit": True}})["result"]["isError"])
            self.assertEqual(respond(workspace, "{")["error"]["code"], -32700)
            self.assertIsNone(respond(workspace, '{"jsonrpc":"2.0","method":"notifications/initialized"}'))
