"""Build and smoke-test the portable archive without writing to dist/."""

from pathlib import Path
import subprocess
import sys
import tempfile

from build_zipapp import build


def main():
    with tempfile.TemporaryDirectory(prefix="eminhub-portable-") as folder:
        archive = build(Path(folder) / "eminhub.pyz")
        subprocess.run([sys.executable, "-I", str(archive), "--help"],
                       check=True, stdout=subprocess.DEVNULL, timeout=30)
    print("Portable archive: PASS")


if __name__ == "__main__":
    main()
