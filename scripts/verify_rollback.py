"""Exercise Studio install and rollback using synthetic files in a temporary root."""

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RELEASE_SCRIPT = ROOT / "scripts/studio-release.ps1"
FILES = ("EminHub.exe", "eminhub-cli.exe", "README.md")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def package(root, version):
    contents = {name: f"synthetic {version} {name}\n".encode() for name in FILES}
    path = root / f"{version}.zip"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in contents.items():
            archive.writestr(name, data)
    return path, sha(path.read_bytes()), contents


def run_release(root, action, package_path=None, checksum=None, success=True):
    # An explicit temporary root and isolated app-data variables prevent access
    # to the user's installed releases. Synthetic executables are never run.
    env = dict(os.environ, LOCALAPPDATA=str(root / "local"), APPDATA=str(root / "roaming"))
    command = ["pwsh", "-NoProfile", "-NonInteractive", "-File", str(RELEASE_SCRIPT),
               "-Root", str(root / "releases"), "-Action", action]
    if package_path is not None:
        command.extend(["-Package", str(package_path), "-Sha256", checksum])
    result = subprocess.run(command, env=env, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=45)
    require((result.returncode == 0) == success,
            f"{action}: unexpected exit {result.returncode}: {result.stderr}")


def check_release(root, expected, checksum):
    state = json.loads((root / "releases/active.json").read_text(encoding="utf-8-sig"))
    current = state["current"]
    require(current["sha256"].lower() == checksum.lower(), "Active package checksum differs")
    folder = root / "releases" / current["id"]
    require({p.name for p in folder.iterdir()} == set(expected), "Release inventory differs")
    for name, data in expected.items():
        digest = sha((folder / name).read_bytes())
        require(digest == sha(data) == current["files"][name].lower(), f"Checksum differs: {name}")
    return folder


def main():
    with tempfile.TemporaryDirectory(prefix="eminhub-rollback-") as tmp:
        root = Path(tmp)
        a, a_sha, a_files = package(root, "A")
        b, b_sha, b_files = package(root, "B")
        run_release(root, "Install", a, a_sha)
        a_folder = check_release(root, a_files, a_sha)

        data = root / "local/EminHub"
        data.mkdir(parents=True)
        db = data / "notes.sqlite3"
        with sqlite3.connect(db) as connection:
            connection.execute("PRAGMA user_version=1")
            connection.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
            connection.execute("INSERT INTO notes VALUES (1, ?)", ("Synthetic note",))
        connection.close()
        (data / "studio-project-draft.dat").write_bytes(b"synthetic draft\n")
        (data / "studio-recovery.dat").write_bytes(b"synthetic recovery\n")
        snapshot = {p.name: sha(p.read_bytes()) for p in data.iterdir()}

        def check_data():
            require({p.name: sha(p.read_bytes()) for p in data.iterdir()} == snapshot,
                    "User data changed")

        run_release(root, "Install", b, b_sha)
        check_release(root, b_files, b_sha)
        check_data()
        active = root / "releases/active.json"
        active_before = active.read_bytes()
        run_release(root, "Install", a, "0" * 64, success=False)
        require(active.read_bytes() == active_before, "Wrong SHA changed active release")
        corrupt = root / "corrupt.zip"
        corrupt.write_bytes(b"not a ZIP archive")
        run_release(root, "Install", corrupt, sha(corrupt.read_bytes()), success=False)
        require(active.read_bytes() == active_before, "Corrupt archive changed active release")
        check_release(root, b_files, b_sha)
        check_data()

        binary = a_folder / "EminHub.exe"
        binary.write_bytes(b"tampered synthetic binary")
        try:
            run_release(root, "Rollback", success=False)
            require(active.read_bytes() == active_before, "Tampered rollback changed active release")
        finally:
            binary.write_bytes(a_files["EminHub.exe"])
        run_release(root, "Rollback")
        check_release(root, a_files, a_sha)
        check_data()
    print("Rollback PASS: A -> B -> A, file and data hashes, invalid SHA/ZIP and tampered rollback")


if __name__ == "__main__":
    main()
