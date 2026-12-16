import json
from pathlib import Path
import tempfile
import unittest

from scripts.soak_workspace import run
from scripts.summarize_soak import summarize


class SoakReportTests(unittest.TestCase):
    def test_real_run_and_existing_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.jsonl"
            result = run(1, 2, 0.2, report)
            content = report.read_text(encoding="utf-8")
            summary = summarize(content.splitlines(), 1)
            self.assertTrue(summary["ok"])
            self.assertEqual(summary["iterations"], result["iterations"])
            self.assertFalse(summarize(content.splitlines(), 7200)["ok"])
            self.assertFalse(summarize(content.splitlines(), minimum_workers=4)["ok"])
            self.assertEqual(summary["max_record_gap_seconds"], result["seconds"])
            with self.assertRaises(FileExistsError):
                run(1, 2, report=report)
            self.assertEqual(content, report.read_text(encoding="utf-8"))

    def test_incomplete_and_legacy(self):
        start = '{"event":"start","workers":1,"target_seconds":90}'
        sample = '{"event":"sample","seconds":60,"iterations":[100]}'
        self.assertFalse(summarize([start, sample])["completed"])
        legacy = summarize(['{"iterations":[20],"resident_bytes":1024}',
                            '{"iterations":[80],"resident_bytes":1000}'])
        self.assertFalse(legacy["ok"])
        self.assertEqual(legacy["memory_delta_bytes"], -24)
        self.assertIsNone(legacy["seconds"])
        self.assertIsNone(legacy["max_record_gap_seconds"])

    def test_reject_corrupt_reports(self):
        start = dict(event="start", workers=1, target_seconds=90)
        sample = dict(event="sample", seconds=60, iterations=[100])
        end = dict(event="finish", ok=True, seconds=90, iterations=[150], workers=1)
        for rows in ([], [start, start], [start, sample, dict(end, seconds=70)],
                     [start, sample, dict(end, iterations=[99])], [start, end, end],
                     [start, dict(sample, seconds=float("nan"))],
                     [start, dict(end, iterations=[True])], [start, dict(end, ok=False)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                summarize(map(json.dumps, rows))
