import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from eminhub.assets import verify_assets


class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "assets/files"
        self.folder.mkdir(parents=True)
        self.manifest = self.root / "assets/manifest.json"
        self.entry = {"id": "one", "filename": "clip.mp4",
                      "sha256": hashlib.sha256(b"media").hexdigest()}
        self.manifest.write_text(json.dumps([self.entry]), encoding="utf-8")
        (self.folder / "clip.mp4").write_bytes(b"media")

    def test_complete_inventory_and_unlisted_items(self):
        report = verify_assets(self.root, strict=True)
        self.assertTrue(report["ok"])
        self.assertEqual(report["verified_bytes"], 5)
        (self.folder / "other").mkdir()
        (self.folder / "other/private").write_bytes(b"x")
        (self.folder / "extra").write_bytes(b"x")
        report = verify_assets(self.root, strict=True)
        self.assertFalse(report["ok"])
        self.assertEqual(report["unregistered"], ["extra", "other"])
        self.assertNotIn("unregistered", verify_assets(self.root))

    def test_empty_inventory_requires_explicit_strict_check(self):
        self.manifest.write_text("[]", encoding="utf-8")
        self.assertTrue(verify_assets(self.root)["ok"])
        self.assertFalse(verify_assets(self.root, strict=True)["ok"])

    def test_duplicate_filename(self):
        self.manifest.write_text(json.dumps([self.entry, dict(self.entry, id="two")]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            verify_assets(self.root, strict=True)

    @patch("eminhub.assets.shutil.which", return_value="ffprobe")
    @patch("eminhub.assets.subprocess.run")
    def test_probe_failures_and_success(self, run, which):
        run.side_effect = subprocess.TimeoutExpired("ffprobe", 30)
        report = verify_assets(self.root, True, strict=True)
        self.assertFalse(report["ok"])
        self.assertEqual(report["assets"][0]["media"], "probe timed out")
        run.side_effect = None
        run.return_value.returncode = 0
        run.return_value.stdout = b"bad"
        self.assertFalse(verify_assets(self.root, True, strict=True)["ok"])
        run.return_value.stdout = b'{"streams":[{"codec_type":"video"}]}'
        self.assertTrue(verify_assets(self.root, True, strict=True)["ok"])
        which.return_value = None
        self.assertFalse(verify_assets(self.root, True, strict=True)["ok"])
        self.assertTrue(verify_assets(self.root, True)["ok"])

    @patch("eminhub.assets.subprocess.run")
    def test_mismatch_not_probed_or_counted(self, run):
        (self.folder / "clip.mp4").write_bytes(b"changed")
        report = verify_assets(self.root, True, strict=True)
        self.assertFalse(report["ok"])
        self.assertEqual(report["verified_bytes"], 0)
        run.assert_not_called()
