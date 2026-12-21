import json
from pathlib import Path
import tempfile
import unittest

from scripts.arsiv.soak_workspace import run
from scripts.arsiv.summarize_soak import summarize, summarize_studio


class StudioReportTests(unittest.TestCase):
    def test_runner_receipt_and_changed_logs(self):
        import hashlib
        from scripts.arsiv.summarize_soak import verify_studio_completion
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            runner, report, memory = (base / name for name in ("runner.exe", "studio-soak.jsonl", "memory.csv"))
            runner.write_bytes(b"synthetic fixture only")
            report.write_bytes(b"cycle data")
            memory.write_bytes(b"memory data")
            data = {"exit_code": 0, "target_seconds": 60, "elapsed_s": 61, "cycles": 13}
            for key, path in (("runner", runner), ("log", report), ("memory", memory)):
                data[key + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest().upper()
            receipt = base / "completion.json"
            result = {"seconds": 61, "cycles": 13}
            for changes in (dict(exit_code=1), dict(exit_code=False), dict(cycles=14), dict(target_seconds=62)):
                receipt.write_text(json.dumps(dict(data, **changes)), encoding="utf-8")
                with self.assertRaises(ValueError):
                    verify_studio_completion(report, memory, result)
            receipt.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_studio_completion(report, None, result)
            for file in (runner, memory, report):
                old = file.read_bytes()
                file.write_bytes(b"other")
                with self.assertRaises(ValueError):
                    verify_studio_completion(report, memory, result)
                file.write_bytes(old)
            self.assertNotIn("completed", result)
            verify_studio_completion(report, memory, result)
            self.assertTrue(result["completed"])
            with self.assertRaises(ValueError):
                verify_studio_completion(report, memory, dict(result, memory_span_seconds=0))

    def test_cycles_and_memory(self):
        rows = [dict(cycle=i, elapsed_s=(i - 1) * 5, ms=i, cancel=i % 2 == 1)
                for i in range(1, 301)]
        memory = ["2026-12-18T01:18:45.6699214Z,1000", "2026-12-18T01:19:00Z,880"]
        result = summarize_studio(map(json.dumps, rows), 1495, memory)
        self.assertTrue(result["ok"])
        self.assertEqual((result["p50_ms"], result["p95_ms"], result["max_ms"]), (150, 285, 300))
        self.assertEqual((result["cancelled"], result["completed_answers"]), (150, 150))
        self.assertEqual((result["peak_sample_bytes"], result["memory_delta_bytes"]), (1000, -120))
        self.assertAlmostEqual(result["memory_span_seconds"], 14.33, places=2)
        self.assertEqual(result["memory_max_gap_seconds"], result["memory_span_seconds"])
        self.assertFalse(summarize_studio(map(json.dumps, rows), 1500)["ok"])

    def test_invalid_studio_samples(self):
        first = dict(cycle=1, elapsed_s=0, ms=20, cancel=True)
        second = dict(cycle=2, elapsed_s=5, ms=28, cancel=False)
        for change in (dict(cycle=3), dict(cancel=0), dict(cancel=True), dict(ms=True),
                       dict(elapsed_s=4), dict(ms=6000), dict(ms=-1), dict(extra=1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                summarize_studio(map(json.dumps, [first, dict(second, **change)]), 5)
        stamp = "2026-12-18T01:18:45Z,1000"
        for memory in ([], [stamp, stamp], ["bad,100"], ["2026-12-18T01:18:45Z,-1"]):
            with self.assertRaises(ValueError):
                summarize_studio(map(json.dumps, [first, second]), 5, memory)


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

class RecoveryReportTests(unittest.TestCase):
    def summary(self, *rows, minimum=0):
        from scripts.arsiv.summarize_soak import summarize_recovery
        return summarize_recovery(map(json.dumps, rows), minimum)

    def test_recovery_thresholds(self):
        first = dict(seconds=60, cycles=4, stale_rejections=2, restores=2, completed=False)
        end = dict(seconds=125, cycles=9, stale_rejections=3, restores=6, completed=True)
        self.assertFalse(self.summary(first)["ok"])
        self.assertFalse(self.summary(first, end, minimum=600)["ok"])
        result = self.summary(first, end, minimum=125)
        self.assertTrue(result["ok"])
        self.assertEqual(result["max_record_gap_seconds"], 65)
        self.assertFalse(self.summary(dict(end, cycles=1, stale_rejections=1, restores=0))["ok"])

    def test_invalid_recovery(self):
        first = dict(seconds=60, cycles=4, stale_rejections=2, restores=2, completed=False)
        end = dict(seconds=125, cycles=9, stale_rejections=3, restores=6, completed=True)
        for rows in ([], [first, first], [end, first], [dict(end, completed=1)],
                     [dict(end, seconds=float("inf"))], [dict(end, cycles=True)],
                     [dict(end, stale_rejections=4, restores=5)], [first, dict(end, seconds=59)],
                     [first, dict(first, seconds=61)], [dict(end, restores=6.0)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.summary(*rows)

    def test_duplicate_keys(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            summarize(['{"iterations":[1],"iterations":[2]}'])

    def test_boolean_rejection_count(self):
        start = dict(event="start", workers=2, target_seconds=1)
        end = dict(event="finish", workers=2, seconds=1, ok=True, iterations=[2, 2],
                   contention=dict(ordered="passed", simultaneous="passed", rejected=True))
        with self.assertRaises(ValueError):
            summarize(map(json.dumps, [start, end]))

    def test_interruption_matrix(self):
        from scripts.arsiv.summarize_soak import summarize_recovery
        row = dict(seconds=70, target_seconds=70, cycles=30, restored_files=60,
                   manual_files=40, completed=True)

        def check(*records):
            return summarize_recovery(map(json.dumps, records), interruptions=True)

        self.assertTrue(check(row)["ok"])
        self.assertFalse(check(dict(row, cycles=29, restored_files=56, manual_files=39))["ok"])
        self.assertTrue(check(dict(row, cycles=61, restored_files=120, manual_files=81))["ok"])
        with self.assertRaises(ValueError):
            check(dict(row, manual_files=41))
        with self.assertRaises(ValueError):
            check(dict(row, target_seconds=71))
        with self.assertRaises(ValueError):
            check(dict(row, completed=False, target_seconds=140),
                  dict(row, cycles=60, restored_files=120, manual_files=80,
                       seconds=120, target_seconds=120))
