from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
import os
import shutil
import hashlib
import json


class DistributionTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "Windows PowerShell required")
    def test_source_launcher_ignores_stale_archive_unless_requested(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            for name in ("scripts", "src/eminhub", "dist"):
                (project / name).mkdir(parents=True)
            shutil.copyfile(root / "scripts/start.ps1", project / "scripts/start.ps1")
            (project / "src/eminhub/__init__.py").write_text("", encoding="utf-8")
            (project / "src/eminhub/__main__.py").write_text("print('source-version')", encoding="utf-8")
            with zipfile.ZipFile(project / "dist/eminhub.pyz", "w") as archive:
                archive.writestr("__main__.py", "print('archive-version')")
            command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                       "-File", str(project / "scripts/start.ps1"), "-Mode", "status"]
            source = subprocess.run(command, check=True, capture_output=True, text=True)
            packaged = subprocess.run(command + ["-Archive"], check=True, capture_output=True, text=True)
            self.assertIn("source-version", source.stdout)
            self.assertIn("archive-version", packaged.stdout)

    def test_bundle_verifier_rejects_wrong_version_and_tampering(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / "bundle.zip"
            subprocess.run([sys.executable, str(root / "scripts/build_bundle.py"),
                            "--output", str(bundle)], check=True, capture_output=True)
            command = [sys.executable, str(root / "scripts/verify_bundle.py"), str(bundle)]
            result = subprocess.run(command, check=True, capture_output=True, text=True)
            self.assertEqual(len(json.loads(result.stdout)["sha256"]), 64)
            self.assertNotEqual(subprocess.run(command + ["--version", "wrong"],
                                               capture_output=True).returncode, 0)
            with zipfile.ZipFile(bundle) as archive:
                files = {name: archive.read(name) for name in archive.namelist()}
            files["start.cmd"] = b"tampered"
            with zipfile.ZipFile(bundle, "w") as archive:
                for name, content in files.items():
                    archive.writestr(name, content)
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)

    def test_repeated_builds_are_identical(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            for script in ("build_zipapp.py", "build_bundle.py"):
                outputs = [Path(directory) / (str(i) + "-" + script + ".zip") for i in range(2)]
                for output in outputs:
                    subprocess.run([sys.executable, str(root / "scripts" / script),
                                    "--output", str(output)], check=True, capture_output=True)
                self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes())

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "Windows PowerShell required")
    def test_windows_install_and_update(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            bundle = base / "bundle.zip"
            subprocess.run([sys.executable, str(root / "scripts/build_bundle.py"), "--output", str(bundle)],
                           check=True, capture_output=True)
            with zipfile.ZipFile(bundle) as package:
                package.extractall(base / "unpacked")
            target = base / "installed"
            command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                       str(base / "unpacked/install.ps1"), "-InstallDirectory", str(target),
                       "-PythonPath", sys.executable]
            result = subprocess.run(command, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            marker = target / "user-data.txt"
            marker.write_text("keep", encoding="utf-8")
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            subprocess.run(command + ["-Force"], check=True, capture_output=True)
            self.assertEqual(marker.read_text(encoding="utf-8"), "keep")
            if os.name == "nt":
                import ctypes
                from ctypes import wintypes
                kernel = ctypes.WinDLL("kernel32", use_last_error=True)
                create = kernel.CreateFileW
                create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
                create.restype = wintypes.HANDLE
                handle = create(str(target / "start.cmd"), 0x80000000, 1, None, 3, 0, None)
                self.assertNotEqual(handle, wintypes.HANDLE(-1).value)
                original_archive = (target / "eminhub.pyz").read_bytes()
                (target / "eminhub.pyz").write_bytes(b"previous version")
                try:
                    self.assertNotEqual(subprocess.run(command + ["-Force"], capture_output=True).returncode, 0)
                finally:
                    kernel.CloseHandle(wintypes.HANDLE(handle))
                self.assertEqual((target / "eminhub.pyz").read_bytes(), b"previous version")
                (target / "eminhub.pyz").write_bytes(original_archive)
            self.assertEqual(Path((target / "python-path.txt").read_text(encoding="utf-8-sig")).resolve(),
                             Path(sys.executable).resolve())
            launched = subprocess.run(["cmd", "/d", "/c", str(target / "start.cmd"), "--help"],
                                      check=True, capture_output=True, text=True)
            self.assertIn("smoke", launched.stdout)
            result = subprocess.run([sys.executable, "-I", str(target / "eminhub.pyz"), "--help"],
                                    check=True, capture_output=True, text=True)
            self.assertIn("smoke", result.stdout)
            (base / "unpacked/eminhub.pyz").write_bytes(b"corrupt")
            rejected = subprocess.run(command + ["-Force"], capture_output=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertNotEqual((target / "eminhub.pyz").read_bytes(), b"corrupt")

    def test_windows_bundle_contains_launcher_and_runnable_archive(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / "bundle.zip"
            subprocess.run([sys.executable, str(root / "scripts/build_bundle.py"),
                            "--output", str(bundle)], check=True, capture_output=True)
            with zipfile.ZipFile(bundle) as package:
                self.assertEqual(set(package.namelist()), {"eminhub.pyz", "start.cmd", "README.txt", "install.ps1", "launch-installed.ps1", "checksums.json"})
                manifest = json.loads(package.read("checksums.json"))
                for name, checksum in manifest.items():
                    self.assertEqual(hashlib.sha256(package.read(name)).hexdigest(), checksum)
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
