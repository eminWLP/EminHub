import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts.arsiv.watch_studio import status, watch


class WatchTests(unittest.TestCase):
    def test_progress_never_certifies_an_unfinished_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(status(root, 60)["state"], "waiting")
            log = root / "studio-soak.jsonl"
            log.write_text('{"cycle":1,"elapsed_s":5,"ms":20,"cancel":true}\n'
                           '{"cycle":2,"elapsed_s":10,"ms":20,"cancel":false}\n')
            progress = status(root, 10)
            self.assertFalse(progress["verified"])
            self.assertEqual(progress["state"], "running")
            self.assertNotIn("ok", progress)
            with patch("scripts.arsiv.watch_studio.time.time", return_value=log.stat().st_mtime + 121):
                self.assertEqual(status(root, 60)["state"], "stalled")
            self.assertFalse((root / "verified-summary.json").exists())

    def test_receipt_and_repeat(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            runner = root / "runner.exe"
            runner.write_bytes(b"fixture")
            log = root / "studio-soak.jsonl"
            log.write_text("".join(json.dumps(dict(cycle=i, elapsed_s=i*5, ms=7,
                                                  cancel=bool(i%2))) + "\n"
                                   for i in range(1, 10)), encoding="utf-8")
            memory = root / "memory.csv"
            memory.write_text("2026-01-01T00:00:15Z,100\n2026-01-01T00:00:30Z,105\n")
            receipt = dict(exit_code=0, cycles=9, target_seconds=45, elapsed_s=45)
            for key, path in (("runner", runner), ("memory", memory), ("log", log)):
                receipt[key + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest().upper()
            (root / "completion.json").write_text(json.dumps(receipt))
            dest = root / "verified-summary.json"
            self.assertEqual(status(root, 7200)["state"], "failed")
            self.assertTrue(status(root, 45)["verified"])
            self.assertFalse(dest.exists())
            self.assertEqual(watch(root, 7200, 5), 1)
            self.assertFalse(dest.exists())
            self.assertEqual(watch(root, 45, 5), 0)
            self.assertEqual(watch(root, 45, 5), 0)
            self.assertTrue(json.loads(dest.read_bytes())["ok"])
            dest.write_bytes(b"preserve")
            with self.assertRaisesRegex(ValueError, "differs"):
                watch(root, 45, 5)
            self.assertEqual(dest.read_bytes(), b"preserve")

    def test_short_deadline(self):
        with tempfile.TemporaryDirectory() as tmp, patch("scripts.arsiv.watch_studio.time") as clock:
            clock.monotonic.side_effect = [0, 0, 1]
            with self.assertRaises(TimeoutError):
                watch(Path(tmp), 60, 1)
            clock.sleep.assert_called_once_with(1)
