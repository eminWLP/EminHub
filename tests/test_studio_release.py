"""Exercise the actual Windows installer in an isolated, synthetic release directory."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile


@unittest.skipUnless(sys.platform == "win32" and shutil.which("pwsh"), "Windows PowerShell 7 required")
class StudioReleaseTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.base = Path(sandbox.name)
        self.root = self.base / "Sürüm alanı"
        self.script = Path(__file__).resolve().parents[1] / "scripts/studio-release.ps1"

    def package(self, name, extra=None):
        path = self.base / (name + ".zip")
        with ZipFile(path, "w") as archive:
            for filename in ("EminHub.exe", "eminhub-cli.exe", "README.md"):
                archive.writestr(filename, name)
            if extra:
                archive.writestr(extra, "unexpected")
        return path, hashlib.sha256(path.read_bytes()).hexdigest()

    def invoke(self, action, package=None, ok=True):
        args = ["pwsh", "-NoProfile", "-NonInteractive", "-File", str(self.script),
                "-Action", action, "-Root", str(self.root)]
        if package:
            args.extend(["-Package", str(package[0]), "-Sha256", package[1]])
        result = subprocess.run(args, capture_output=True, timeout=30)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result

    def active(self):
        state = json.loads((self.root / "active.json").read_text("utf-8"))
        return self.root / state["current"]["id"]

    def test_update_interruption_and_rollback(self):
        marker = self.base / "notes.sqlite3"
        marker.write_bytes(b"user-data")
        self.invoke("Install", self.package("first"))
        first = self.active()
        self.invoke("Rollback", ok=False)
        (self.root / "pending-interrupted.json").write_bytes(b"{")
        self.invoke("Status")
        self.assertEqual(self.active(), first)
        self.invoke("Install", self.package("second"))
        second = self.active()
        self.assertNotEqual(first, second)
        unused = self.root / ("release-" + "a" * 32)
        unused.mkdir()
        (unused / "README.md").write_bytes(b"old")
        (unused / "unrelated.txt").write_bytes(b"unrelated")
        before = (self.root / "active.json").read_bytes()
        report = json.loads(self.invoke("Storage").stdout)
        self.assertEqual(report["unreferencedBytes"], 3)
        self.assertEqual(report["releaseBytes"], 3 * (5 + 6) + 3)
        roles = {row["id"]: row["role"] for row in report["releases"]}
        self.assertEqual(roles, {first.name: "previous", second.name: "current",
                                 unused.name: "unreferenced"})
        self.assertEqual((self.root / "active.json").read_bytes(), before)
        (second / "EminHub.exe").write_bytes(b"damaged")
        self.invoke("Status", ok=False)
        self.invoke("Rollback")
        self.assertEqual(self.active(), first)
        self.assertEqual((first / "EminHub.exe").read_bytes(), b"first")
        self.invoke("Rollback", ok=False)
        self.assertEqual(self.active(), first)
        self.assertEqual(marker.read_bytes(), b"user-data")

    def test_bad_archives_preserve_active_release(self):
        self.invoke("Install", self.package("first"))
        first = self.active()
        self.invoke("Install", (self.package("bad")[0], "0" * 64), ok=False)
        self.invoke("Install", self.package("private", "../personal.txt"), ok=False)
        self.assertFalse((self.root / "personal.txt").exists())
        self.assertEqual(self.active(), first)
        self.assertEqual(len(list(self.root.glob("release-*"))), 1)
