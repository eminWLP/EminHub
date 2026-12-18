from pathlib import Path
import json
import tempfile
import unittest

from eminhub.knowledge import ranked_search, search, list_files
from eminhub.mcp_server import respond
from eminhub.workspace import Workspace
from eminhub.assistant import ResearchAssistant, Step, source_labels


class RankedSearchTests(unittest.TestCase):
    def test_list_uses_one_metadata_snapshot_after_policy_check(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(folder)
            item = ws.root / "not-ışık.md"
            item.write_bytes(b"abc")
            original = Path.stat
            calls = []
            def count(path, *args, **kwargs):
                if path == item:
                    calls.append(kwargs.get("follow_symlinks", True))
                return original(path, *args, **kwargs)
            with patch("eminhub.knowledge._allowed", return_value=True), patch.object(Path, "stat", count):
                self.assertEqual(list_files(ws), [{"path": item.name, "bytes": 3}])
            self.assertEqual(calls, [False])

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
