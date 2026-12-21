from pathlib import Path
import tempfile
import unittest

from eminhub import metrics


class MetricsTests(unittest.TestCase):
    def test_opt_in_and_grouped_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            metrics.record(root, "code", "codex", "baseline", 100, 2, False, True)
            self.assertFalse((root / metrics.PATH).exists())
            metrics.record(root, "code", "codex", "baseline", 100, 2, False, True, True)
            metrics.record(root, "code", "antigravity", "followup", 70, 1, True, False, True)
            report = metrics.report(root)
            self.assertEqual(report["periods"]["baseline"]["median_seconds"], 100)
            self.assertEqual(report["by_kind_agent"]["code/antigravity"]["followup"]["quota_interruptions"], 1)
            with self.assertRaises(ValueError):
                metrics.record(root, "code", "codex", "baseline", -1, 0, False, True, True)

    def test_changes_compare_same_group_and_only_accepted_times(self):
        with tempfile.TemporaryDirectory() as folder:
            def add(period, seconds, accepted, agent="codex"):
                metrics.record(folder, "code", agent, period, seconds, 0, not accepted, accepted, True)
            add("baseline", 80, True)
            add("baseline", 1, False)
            add("followup", 60, True)
            add("followup", 100, True, "antigravity")
            report = metrics.report(folder, "code", "codex")
            self.assertEqual(report["periods"]["followup"]["count"], 1)
            self.assertEqual(report["changes"], {"code/codex": {
                "accepted_median_seconds": -20,
                "acceptance_percentage_points": 50,
                "quota_interruption_percentage_points": -50}})
            self.assertIsNone(metrics.report(folder)["changes"]["code/antigravity"])
            self.assertEqual(metrics.report(folder, "design")["changes"], {})

    def test_missing_acceptance_and_duplicate_log(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            metrics.record(folder, "code", "codex", "baseline", 1, 0, True, False, True)
            metrics.record(folder, "code", "codex", "followup", 5, 0, False, True, True)
            change = metrics.report(folder)["changes"]["code/codex"]
            self.assertIsNone(change["accepted_median_seconds"])
            path = Path(folder) / metrics.PATH
            rows = json.loads(path.read_bytes())
            path.write_text(json.dumps(rows + rows), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                metrics.report(folder)
