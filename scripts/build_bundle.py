"""Build a Windows portable bundle requiring an installed Python runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import zipfile

from build_zipapp import build

LAUNCHER = r"""@echo off
setlocal DisableDelayedExpansion
if exist "%~dp0python-path.txt" goto installed
if "%~1"=="" (
  set "EMINHUB_MODE=gui"
) else (
  set "EMINHUB_MODE="
)
where py >nul 2>nul
if not errorlevel 1 (
  if defined EMINHUB_MODE (
    py -3 "%~dp0eminhub.pyz" launch
  ) else (
    py -3 "%~dp0eminhub.pyz" %*
  )
  exit /b
)
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or newer is required.
  exit /b 1
)
if defined EMINHUB_MODE (
  python "%~dp0eminhub.pyz" launch
) else (
  python "%~dp0eminhub.pyz" %*
)
exit /b
:installed
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch-installed.ps1" %*
exit /b %errorlevel%
"""

GUIDE = """EminHub Windows portable bundle

Requirements: Python 3.11+ with Tkinter, and Ollama for model chat.

Run start.cmd to open the desktop interface.
Run start.cmd configure --model MODEL_NAME to save startup settings.
Run start.cmd doctor to check your environment.
Run start.cmd --help to list commands.
Run powershell -NoProfile -File install.ps1 to install application files locally.
Use -Force to update an existing installation. User profiles are stored separately.

Local chat and note files may contain private information.
Keep them in a private directory.
"""


def bundle(destination):
    destination = Path(destination).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        archive = build(Path(folder) / "eminhub.pyz")
        files = {"eminhub.pyz": archive.read_bytes(),
                 "start.cmd": LAUNCHER.replace("\n", "\r\n").encode("utf-8"),
                 "install.ps1": Path(__file__).with_name("install.ps1").read_bytes(),
                 "launch-installed.ps1": Path(__file__).with_name("launch-installed.ps1").read_bytes()}
        manifest = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as package:
            for name, data in files.items():
                package.writestr(name, data)
            package.writestr("checksums.json", json.dumps(manifest, indent=2))
            package.writestr("README.txt", GUIDE)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="dist/eminhub-windows.zip")
    print(bundle(parser.parse_args().output))
