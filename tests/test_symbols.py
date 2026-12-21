import json
import tempfile
import unittest
from pathlib import Path

from eminhub.mcp_server import respond
from eminhub.symbols import lookup
from eminhub.workspace import Workspace


class SymbolTests(unittest.TestCase):
    def test_large_scan_reuses_unchanged_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(tmp)
            for index in range(80):
                (Path(tmp) / f"case{index}.py").write_text(f"def fn{index}(): pass")
            self.assertEqual(lookup(ws, "fn42")["reused"], 0)
            self.assertEqual(lookup(ws, "fn42")["reused"], 80)
            (Path(tmp) / "case42.py").write_text("def fn99(): pass")
            changed = lookup(ws, "fn42")
            self.assertEqual(changed["reused"], 79)
            self.assertEqual(changed["rows"], [])
            self.assertEqual(len(lookup(ws, "fn99")["rows"]), 1)

    def test_alias_cache_and_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = Workspace(root)
            (root / "library.py").write_text("def save(): pass")
            usage = root / "test_use.py"
            usage.write_text("from library import save as run\nrun()\n# save()")
            (root / "memory").mkdir()
            (root / "memory" / "private.py").write_text("save()")
            (root / "broken.py").write_text("def ???")
            result = lookup(ws, "save")
            self.assertEqual([h["kind"] for h in result["rows"]], ["definition", "import", "call"])
            self.assertEqual(result["skipped"], 1)
            self.assertTrue(result["rows"][2]["test"])
            self.assertEqual(lookup(ws, "save")["reused"], 2)
            usage.write_text("print('save()')")
            self.assertEqual(len(lookup(ws, "save")["rows"]), 1)

    def test_mcp_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(tmp)
            def call(**args):
                return respond(ws, json.dumps({"id":1,"jsonrpc":"2.0","method":"tools/call",
                    "params":{"name":"python_symbols","arguments":args}}))["result"]
            self.assertNotIn("isError", call(symbol="save"))
            for args in ({"symbol":"../file"}, {"symbol":"save","limit":True}, {"symbol":"save","path":"private"}):
                self.assertTrue(call(**args)["isError"])
