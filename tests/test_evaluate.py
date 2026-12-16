from pathlib import Path
import json
import tempfile
import unittest

from eminhub.evaluate import evaluate, compare
from eminhub.workspace import Workspace


class EvaluationTests(unittest.TestCase):
    def test_many_lines_in_one_file_do_not_hide_other_documents(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "docs"
            root.mkdir()
            (root / "a.txt").write_text("python\n" * 40, encoding="utf-8")
            (root / "b.txt").write_text("python", encoding="utf-8")
            cases = Path(folder) / "cases.json"
            cases.write_text('[{"query":"python","expected":["a.txt","b.txt"]}]', encoding="utf-8")
            self.assertEqual(evaluate(Workspace(root), cases, 2)["mean_recall"], 1)

    def test_unanswerable_queries_are_counted_separately(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "docs"
            root.mkdir()
            (root / "a.txt").write_text("python")
            cases = Path(folder) / "cases.json"
            cases.write_text('[{"query":"python","expected":[]},{"query":"unknown","expected":[]}]')
            report = evaluate(Workspace(root), cases)
            self.assertIsNone(report["mean_recall"])
            self.assertEqual(report["false_hits"], 1)
            self.assertEqual(report["no_result_count"], 1)
            self.assertGreaterEqual(report["p95_ms"], report["median_ms"])

    def test_evaluation_counts_distinct_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "a.txt").write_text("python\npython\npython", encoding="utf-8")
            (root / "b.txt").write_text("python", encoding="utf-8")
            cases = Path(folder) / "cases.json"
            cases.write_text('[{"query":"python","expected":["a.txt","b.txt"]}]', encoding="utf-8")
            self.assertEqual(evaluate(Workspace(root), cases, 2)["mean_recall"], 1)

    def test_compare_reports_both_modes_and_delta(self):
        class Index:
            def query(self, query, limit, *, distinct_paths=False):
                return [{"path": "guide.txt", "line": 1, "text": "python install"}]

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.txt").write_text("python install", encoding="utf-8")
            cases = Path(folder) / "cases.json"
            cases.write_text('[{"query":"python","expected":["guide.txt"]}]', encoding="utf-8")
            report = compare(Workspace(root), cases, Index())
            self.assertEqual(report["delta"]["mean_recall"], 0)
            self.assertEqual(report["hybrid"]["mean_recall"], 1)

    def test_reports_recall_and_reciprocal_rank(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.txt").write_text("python install", encoding="utf-8")
            cases = Path(folder) / "cases.json"
            cases.write_text(json.dumps([{"query": "python", "expected": ["guide.txt"]},
                                         {"query": "missing", "expected": ["guide.txt"]}]), encoding="utf-8")
            report = evaluate(Workspace(root), cases)
            self.assertEqual(report["mean_recall"], 0.5)
            self.assertEqual(report["mean_reciprocal_rank"], 0.5)
            cases.write_text('[{"query":"x","expected":["../outside"]}]', encoding="utf-8")
            with self.assertRaises(ValueError):
                evaluate(Workspace(root), cases)
