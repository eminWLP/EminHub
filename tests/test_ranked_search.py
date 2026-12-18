from pathlib import Path
import json
import tempfile
import unittest

from eminhub.knowledge import ranked_search, search, list_files, search_with_report
from eminhub.mcp_server import respond
from eminhub.workspace import Workspace
from eminhub.assistant import ResearchAssistant, Step, source_labels


class RankedSearchTests(unittest.TestCase):
    def test_large_directory_retains_first_matches(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            for name in ("b.txt", "a.txt"):
                (Path(folder) / name).write_text("needle", encoding="utf-8")
            with patch("eminhub.knowledge.SCAN_MAX_ENTRIES", 1):
                for ranked in (True, False):
                    report = search_with_report(Workspace(folder), "needle", ranked=ranked)
                    self.assertTrue(report["scan"]["limited"])
                    self.assertEqual([row["path"] for row in report["matches"]], ["a.txt"])

    def test_search_reports_invalid_text_and_bounds_without_paths(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "bad.txt").write_bytes(b"\xff")
            (root / "binary.txt").write_bytes(b"a\0b")
            (root / "good.txt").write_text("\ufeffneedle", encoding="utf-8")
            (root / "secrets.txt").write_text("needle", encoding="utf-8")
            workspace = Workspace(root)
            for ranked in (False, True):
                report = search_with_report(workspace, "needle", ranked=ranked)
                self.assertEqual([r["path"] for r in report["matches"]], ["good.txt"])
                self.assertEqual(report["matches"][0]["text"], "needle")
                self.assertEqual(report["scan"]["invalid_text"], 2)
                self.assertNotIn("secrets.txt", json.dumps(report))
                with patch("eminhub.knowledge.SCAN_MAX_BYTES", 1):
                    self.assertTrue(search_with_report(workspace, "needle", ranked=ranked)["scan"]["limited"])
                with patch("eminhub.knowledge.SCAN_MAX_ENTRIES", 1):
                    self.assertTrue(search_with_report(workspace, "needle", ranked=ranked)["scan"]["limited"])

    def test_search_diagnostics_are_available_over_mcp(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "note.txt").write_text("needle", encoding="utf-8")
            request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
                "name": "search_files", "arguments": {"query": "needle", "diagnostics": True}}}
            response = respond(Workspace(folder), json.dumps(request))["result"]
            report = json.loads(response["content"][0]["text"])
            self.assertEqual(report["scan"]["files_scanned"], 1)
            self.assertEqual(len(report["matches"]), 1)

    def test_unreadable_files_are_reported_without_local_paths(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "note.txt").write_text("needle", encoding="utf-8")
            workspace = Workspace(folder)
            with patch.object(workspace, "read_bytes", side_effect=PermissionError("LOCAL_PATH_MARKER")):
                report = search_with_report(workspace, "needle")
            self.assertEqual(report["scan"]["unreadable"], 1)
            self.assertNotIn("LOCAL_PATH_MARKER", json.dumps(report))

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
