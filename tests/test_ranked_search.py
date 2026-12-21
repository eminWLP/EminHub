from pathlib import Path
import json
import tempfile
import unittest

from unittest.mock import patch
from eminhub.knowledge import ranked_search, search, list_files, search_status
from eminhub.mcp_server import respond
from eminhub.workspace import Workspace
from eminhub.assistant import ResearchAssistant, Step, source_labels


class RankedSearchTests(unittest.TestCase):
    def test_rank_before_clipping(self):
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(folder)
            term = "a" * 4096
            (ws.root / "a.txt").write_text(term + "\n" + term + "b")
            rows = ranked_search(ws, term)
            self.assertEqual([r["line"] for r in rows], [1])
            self.assertEqual(len(rows[0]["text"]), 500)

    def test_scan_coverage(self):
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(folder)
            (ws.root / "a.txt").write_bytes(b"one\none")
            (ws.root / "b.txt").write_bytes(b"two")
            (ws.root / "c.txt").write_bytes(b"\xff")
            (ws.root / "private").mkdir()
            (ws.root / "private" / "hidden.txt").write_bytes(b"two")
            for ranked in (False, True):
                report = search_status(ws, "two", ranked=ranked)
                self.assertEqual(report["skipped"], 1)
                self.assertEqual(report["scanned"], 2)
                self.assertEqual(report["bytes"], 11)
                self.assertTrue(report["limited"])
                self.assertNotIn("hidden", json.dumps(report))
                self.assertEqual(len(report["rows"]), 1)
                for cap, value, reason in (("SEARCH_BYTES", 7, "bytes"), ("SEARCH_ENTRIES", 1, "entries")):
                    with patch("eminhub.knowledge." + cap, value):
                        partial = search_status(ws, "two", ranked=ranked)
                        self.assertEqual(partial["limits"], [reason])
                        self.assertEqual(partial["rows"], [])
                        self.assertTrue(partial["limited"])
                self.assertIn("results", search_status(ws, "one", 1, ranked=ranked)["limits"])
            with patch("eminhub.knowledge.SEARCH_MATCHES", 1):
                self.assertEqual(search_status(ws, "one", ranked=True)["limits"], ["candidates"])

    def test_mcp_optional_status(self):
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(folder)
            for name in ("search_files", "ranked_search"):
                def call(**args):
                    request = dict(jsonrpc="2.0", id=1, method="tools/call",
                                   params=dict(name=name, arguments=dict(query="absent", **args)))
                    return respond(ws, json.dumps(request))["result"]
                self.assertEqual(json.loads(call()["content"][0]["text"]), [])
                self.assertFalse(json.loads(call(status=True)["content"][0]["text"])["limited"])
                self.assertTrue(call(status=1)["isError"])

    def test_ranks_multiple_terms_and_excludes_hidden_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "one.txt").write_text("python\npython install guide", encoding="utf-8")
            (root / ".hidden.txt").write_text("python install guide", encoding="utf-8")
            (root / "module.rs").write_text("rust module", encoding="utf-8")
            workspace = Workspace(root)
            self.assertEqual([row["path"] for row in list_files(workspace)], ["module.rs", "one.txt"])
            self.assertEqual(search(workspace, "rust")[0]["path"], "module.rs")
            results = ranked_search(workspace, "python install", 2)
            self.assertEqual(results[0]["line"], 2)
            self.assertTrue(all(row["path"] == "one.txt" for row in results))
            request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": "ranked_search", "arguments": {"query": "python install"}}}
            response = respond(workspace, json.dumps(request))
            self.assertEqual(json.loads(response["result"]["content"][0]["text"])[0]["line"], 2)
            class Provider:
                def chat(self, model, messages):
                    return "answer"
            assistant = ResearchAssistant(Provider(), "local", workspace)
            answer, evidence = assistant.answer("python install", [Step("ranked_search", "python install")],
                                                approved=True)
            self.assertEqual(answer, "answer")
            self.assertEqual(source_labels(evidence), ["file: one.txt"])
            _, listing = assistant.answer("files", [Step("list_files", ".")], approved=True)
            self.assertIn("module.rs", source_labels(listing)[0])
            with self.assertRaises(ValueError):
                assistant.answer("files", [Step("list_files", "../")], approved=True)

    def test_late_match_is_visible_in_long_unicode_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            line = "ß " * 2500 + "İSTANBUL" + " açık" * 300
            (root / "long.md").write_text("header\n" + line, encoding="utf-8")
            for operation in (search, ranked_search):
                rows = operation(Workspace(root), "istanbul")
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["line"], 2)
                self.assertIn("İSTANBUL", rows[0]["text"])
                self.assertLessEqual(len(rows[0]["text"]), 500)

    def test_empty_normalized_queries_do_not_match_every_file(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "notes.txt").write_text("anything")
            for operation in (search, ranked_search):
                self.assertEqual(operation(Workspace(folder), "\u0307"), [])
