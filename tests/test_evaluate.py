from pathlib import Path
import json
import tempfile
import unittest

from eminhub.evaluate import evaluate, compare
from eminhub.workspace import Workspace


class EvaluationTests(unittest.TestCase):
    def test_incomplete_scans_are_separate_from_top_k(self):
        class Index:
            def query(self, query, limit, *, distinct_paths=False):
                return []

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "docs"
            root.mkdir()
            for i in range(22):
                (root / f"{i}.txt").write_text("sample")
            cases = Path(folder) / "cases.json"
            cases.write_text('[{"query":"sample","expected":["1.txt"]}]')
            workspace = Workspace(root)
            complete = evaluate(workspace, cases)
            self.assertEqual(complete["incomplete_lexical_scans"], 0)
            self.assertEqual(complete["cases"][0]["lexical"]["limits"], ["results"])
            (root / "invalid.txt").write_bytes(b"\xff")
            for mode in compare(workspace, cases, Index())["text"], evaluate(workspace, cases, index=Index()):
                self.assertEqual(mode["incomplete_lexical_scans"], 1)
                self.assertEqual(mode["cases"][0]["lexical"]["skipped"], 1)
                self.assertNotIn("invalid.txt", json.dumps(mode))

    def test_line_ranges_are_scored_and_validated(self):
        import json
        import tempfile
        from pathlib import Path
        from eminhub.evaluate import evaluate
        from eminhub.workspace import Workspace
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / "workspace"
            root.mkdir()
            (root / "a.md").write_text("first\nneedle value\n", encoding="utf-8")
            cases = base / "cases.json"
            case = {"query": "needle", "expected": ["a.md"], "expected_lines": {"a.md": [2, 2]}}
            cases.write_text(json.dumps([case]), encoding="utf-8")
            self.assertEqual(evaluate(Workspace(root), cases)["mean_line_recall"], 1)
            case["expected_lines"]["a.md"] = [0, 2]
            cases.write_text(json.dumps([case]), encoding="utf-8")
            with self.assertRaises(ValueError):
                evaluate(Workspace(root), cases)

    def test_expanded_benchmark_has_valid_disjoint_holdout(self):
        base = Path(__file__).resolve().parents[1] / "benchmarks"
        training = json.loads((base / "cases-expanded.json").read_text(encoding="utf-8"))
        holdout = json.loads((base / "cases-holdout.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(training) + len(holdout), 100)
        self.assertGreaterEqual(len(holdout), 20)
        self.assertFalse({c["query"] for c in training} & {c["query"] for c in holdout})
        for case in training + holdout:
            for path in case["expected"]:
                self.assertTrue((base / "workspace" / path).is_file(), path)

    def test_missing_expected_document_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            cases = Path(folder) / "cases.json"
            cases.write_text('[{"query":"x","expected":["missing.txt"]}]', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not exist"):
                evaluate(Workspace(root), cases)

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
