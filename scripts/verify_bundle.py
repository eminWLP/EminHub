"""Verify a Windows bundle without extracting or executing its contents."""
import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import zipfile
import tomllib

FILES = {"eminhub.pyz", "start.cmd", "install.ps1", "launch-installed.ps1",
         "checksums.json", "README.txt"}
LIMIT = 16 * 1024 * 1024


def verify(path, expected_version=None):
    path = Path(path)
    if path.stat().st_size > LIMIT:
        raise ValueError("Bundle exceeds size limit")
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if (len(entries) != len(FILES) or {e.filename for e in entries} != FILES
                or sum(e.file_size for e in entries) > LIMIT
                or any(e.flag_bits & 1 for e in entries)):
            raise ValueError("Invalid bundle entries")
        data = {e.filename: archive.read(e) for e in entries}
    manifest = json.loads(data["checksums.json"])
    protected = FILES - {"checksums.json", "README.txt"}
    if manifest != {name: hashlib.sha256(data[name]).hexdigest() for name in protected}:
        raise ValueError("Bundle checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(data["eminhub.pyz"])) as app:
        names = app.namelist()
        if (len(names) != len(set(names)) or "__main__.py" not in names
                or sum(e.file_size for e in app.infolist()) > LIMIT
                or any(n != "__main__.py" and
                       not (n.startswith("eminhub/") and n.endswith(".py")
                            and ".." not in n and "\\" not in n) for n in names)):
            raise ValueError("Invalid application archive")
        module = ast.parse(app.read("eminhub/__init__.py"))
        versions = [node.value.value for node in module.body
                    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)
                    and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets)]
        if len(versions) != 1 or (expected_version and versions[0] != expected_version):
            raise ValueError("Application version mismatch")
    return {"version": versions[0], "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle")
    parser.add_argument("--version")
    parser.add_argument("--project-version", action="store_true")
    args = parser.parse_args()
    version = args.version
    if args.project_version:
        with (Path(__file__).resolve().parents[1] / "pyproject.toml").open("rb") as stream:
            version = tomllib.load(stream)["project"]["version"]
    print(json.dumps(verify(args.bundle, version), indent=2))
