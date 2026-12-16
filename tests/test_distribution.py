from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


class DistributionTests(unittest.TestCase):
    def test_windows_bundle_contains_launcher_and_runnable_archive(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / "bundle.zip"
            subprocess.run([sys.executable, str(root / "scripts/build_bundle.py"),
                            "--output", str(bundle)], check=True, capture_output=True)
            with zipfile.ZipFile(bundle) as package:
                self.assertEqual(set(package.namelist()), {"eminhub.pyz", "start.cmd", "README.txt"})
                package.extractall(directory)
            result = subprocess.run([sys.executable, "-I", str(Path(directory) / "eminhub.pyz"), "--help"],
                                    check=True, capture_output=True, text=True)
            self.assertIn("hybrid", result.stdout)

    def test_archive_runs_without_source_on_pythonpath(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "eminhub.pyz"
            subprocess.run([sys.executable, str(root / "scripts/build_zipapp.py"),
                            "--output", str(archive)], check=True, capture_output=True)
            result = subprocess.run([sys.executable, "-I", str(archive), "--help"],
                                    cwd=directory, capture_output=True, text=True, check=True)
            self.assertIn("eminhub", result.stdout)
            self.assertIn("memory", result.stdout)
            self.assertIn("suggest", result.stdout)
            self.assertIn("web", result.stdout)
