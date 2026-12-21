import tempfile
import unittest
from pathlib import Path

from scripts.verify_studio_source import INPUTS, ROOT, digest, stage


class StudioSourceTests(unittest.TestCase):
    def test_live_warm_summary(self):
        from scripts.arsiv.verify_studio_live import warm_summary, verify
        rows = [dict(first_ms=12, complete_ms=31), dict(first_ms=9, complete_ms=55)]
        summary = warm_summary(rows)
        self.assertEqual(summary["samples"], 2)
        self.assertEqual(summary["first_ms"], dict(min=9, median=10.5, max=12))
        self.assertEqual(summary["complete_ms"], dict(min=31, median=43, max=55))
        for invalid in ([], [dict(first_ms=5, complete_ms=4)],
                        [dict(first_ms=True, complete_ms=4)]):
            with self.assertRaises(ValueError):
                warm_summary(invalid)
        for repeats in (0, 31, False, 2):
            with self.assertRaises(ValueError):
                verify(repeats=repeats)

    def test_inventory_matches_files(self):
        from scripts.verify_studio_source import check_inventory
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            item = folder / "README.md"
            item.write_bytes(b"test")
            files = {item.name: digest(item)}
            row = dict(id=folder.name, role="current", bytes=4, files=1)
            report = dict(releaseBytes=4, unreferencedBytes=0, releases=[row])
            check_inventory(folder, files, report)
            for change in (dict(releaseBytes=5), dict(releases=[]),
                           dict(releases=[dict(row, files=2)])):
                with self.assertRaises(ValueError):
                    check_inventory(folder, files, {**report, **change})
            item.write_bytes(b"edit")
            with self.assertRaisesRegex(ValueError, "checksum"):
                check_inventory(folder, files, report)

    def test_search_benchmark_progress_log(self):
        import json
        from unittest.mock import patch
        from scripts.arsiv.benchmark_studio_search import measure, validate_destinations, verify_log
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cli = root / "cli.exe"
            cli.write_bytes(b"synthetic executable")
            log = root / "progress.jsonl"
            validate_destinations(root / "result.json", log)
            with self.assertRaises(ValueError):
                validate_destinations(log, root / "." / "progress.jsonl")
            with self.assertRaises(ValueError):
                validate_destinations(cli, log)
            with patch("scripts.arsiv.benchmark_studio_search.sample", return_value=1.25):
                result = measure(cli, 3, 4, log)
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([r["event"] for r in records],
                             ["start", "first", "sample", "sample", "sample", "sample", "finish"])
            self.assertTrue(all(r["cli_sha256"] == result["cli_sha256"] for r in records))
            verified = verify_log(log)
            for key in verified:
                self.assertEqual(verified[key], result[key])
            broken = root / "broken.jsonl"
            for changed in (records[:-1], records[:2] + records[3:],
                            [dict(records[0], cli_sha256="invalid"), *records[1:]],
                            [*records[:2], dict(records[2], ms=-1), *records[3:]],
                            [*records[:-1], dict(records[-1], correct_queries=True)]):
                broken.write_text("\n".join(json.dumps(row) for row in changed), encoding="utf-8")
                with self.assertRaises(ValueError):
                    verify_log(broken)
            with self.assertRaises(FileExistsError):
                measure(cli, 1, 1, log)
            failed = root / "failed.jsonl"
            with patch("scripts.arsiv.benchmark_studio_search.sample", side_effect=ValueError("bad result")):
                with self.assertRaises(ValueError):
                    measure(cli, 1, 1, failed)
            self.assertEqual(json.loads(failed.read_text(encoding="utf-8").splitlines()[-1])["event"], "failed")

    def test_benchmark_rejects_invalid_timings(self):
        from scripts.arsiv.benchmark_studio_windows import failure_info, parse_timings
        raw = b'Studio timings: {"stage":"codeRead","failure":"321:2","text":"private"}'
        self.assertEqual(failure_info(raw), {"stage": "codeRead", "failure": "321:2"})
        self.assertEqual(failure_info(b'Studio timings: {"stage":"private","failure":"file"}'), {})
        self.assertEqual(failure_info(b"not JSON"), {})
        valid = b'Studio timings: {"startup_ms":10,"project_switch_ms":2,"join_project_ms":3}'
        self.assertEqual(parse_timings(valid, 20)["startup_ms"], 10)
        for raw, elapsed in ((valid, 5), (valid, float("nan")), (b"missing", 20),
                             (valid.replace(b'"startup_ms":10', b'"startup_ms":0,"startup_ms":10'), 20),
                             (valid.replace(b":10", b":true"), 20),
                             (valid.replace(b":10", b":NaN"), 20)):
            with self.subTest(raw=raw, elapsed=elapsed), self.assertRaises(ValueError):
                parse_timings(raw, elapsed)

    def test_search_benchmark_covers_non_coprime_counts(self):
        from scripts.arsiv.benchmark_studio_search import query_indices
        for count in (1, 2, 7919, 9000):
            indices = query_indices(count, 1000)
            self.assertEqual(len(set(indices)), min(count, 1000))
            self.assertTrue(all(0 <= index < count for index in indices))
        for count, runs in ((0, 1), (-1, 1), (9001, 1), (1, 0), (1, True)):
            with self.assertRaises(ValueError):
                query_indices(count, runs)

    def test_only_listed_inputs_are_copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            target = root / "target"
            source.mkdir()
            target.mkdir()
            expected = stage(ROOT, source)
            # Required outside desktop/src by the renderer and the JSONL worker test.
            self.assertIn("scripts/orbit.html", expected)
            self.assertIn("desktop/tests/fixtures/jsonl_worker.rs", expected)
            for name in ("memory/private.md", "desktop/src/private.rs", "desktop/target/a.exe",
                         "dist/old.zip", "benchmarks/validation_workspace/private.md"):
                path = source / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text("PRIVATE_MARKER", encoding="utf-8")
            self.assertEqual(stage(source, target), expected)
            actual = {p.relative_to(target).as_posix(): digest(p)
                      for p in target.rglob("*") if p.is_file()}
            self.assertEqual(actual, expected)
            self.assertEqual(len(actual), len(INPUTS))

    def test_missing_lockfile_stops_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "desktop").mkdir()
            (root / "desktop/Cargo.toml").touch()
            target = root / "target"
            target.mkdir()
            with self.assertRaises(FileNotFoundError):
                stage(root, target)

    def test_nonempty_target_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            item = target / "existing"
            item.write_bytes(b"preserve")
            with self.assertRaises(ValueError):
                stage(ROOT, target)
            self.assertEqual(item.read_bytes(), b"preserve")
