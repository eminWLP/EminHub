from pathlib import Path
import json
import tempfile
import unittest

from eminhub.evaluate import evaluate, compare
from eminhub.workspace import Workspace


class EvaluationTests(unittest.TestCase):
    def test_compare_reports_both_modes_and_delta(self):
        class Index:
            def query(self, query, limit):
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
