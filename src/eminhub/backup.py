"""Portable, bounded backups of explicitly selected local data."""
import hashlib
import json
from pathlib import Path
import tempfile
import zipfile

from .memory import Memory
from .session import MAX_BYTES, validate_session
from .profile import load_profile

LIMIT = 5 * 1024 * 1024
NAMES = {"session.json", "notes.json", "profile.json"}


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def create_backup(destination, *, session=None, notes=None, profile=None):
    files = {}
    if profile:
        load_profile(profile)
        with Path(profile).open("rb") as stream:
            files["profile.json"] = stream.read(65537)
        if len(files["profile.json"]) > 65536:
            raise ValueError("Profile exceeds 64 KiB")
        # Validate the exact bytes that will be archived.
        validate_profile_payload(files["profile.json"])
    if session:
        source = Path(session)
        with source.open("rb") as stream:
            files["session.json"] = stream.read(MAX_BYTES + 1)
        if len(files["session.json"]) > MAX_BYTES:
            raise ValueError("Session exceeds size limit")
        validate_session_payload(files["session.json"])
    if notes:
        if not Path(notes).is_file():
            raise FileNotFoundError(notes)
        with tempfile.TemporaryDirectory() as folder:
            export = Path(folder) / "notes.json"
            Memory(notes).export(export)
            files["notes.json"] = export.read_bytes()
    if not files:
        raise ValueError("Select a session or notes database")
    manifest = {"version": 1, "files": {name: checksum(data) for name, data in files.items()}}
    destination = Path(destination)
    created = False
    try:
        with destination.open("xb") as stream:
            created = True
            with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
                archive.writestr("manifest.json", json.dumps(manifest))
    except Exception:
        if created:
            destination.unlink(missing_ok=True)
        raise
    return sorted(files)


def validate_session_payload(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("Session exceeds size limit")
    payload = json.loads(raw)
    if not isinstance(payload, dict) or type(payload.get("version")) is not int or payload["version"] != 1:
        raise ValueError("Invalid session backup")
    validate_session(payload.get("model"), payload.get("messages"))


def validate_profile_payload(raw):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "profile.json"
        path.write_bytes(raw)
        return load_profile(path)


def read_backup(source):
    if Path(source).stat().st_size > 12 * 1024 * 1024:
        raise ValueError("Backup archive exceeds size limit")
    with zipfile.ZipFile(source) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if (len(names) != len(set(names)) or "manifest.json" not in names
                or not set(names) - {"manifest.json"} or set(names) - NAMES - {"manifest.json"}
                or any(entry.file_size > LIMIT or entry.flag_bits & 1
                       or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                       or (entry.filename == "manifest.json" and entry.file_size > 16384)
                       for entry in entries)):
            raise ValueError("Invalid backup entries")
        data = {name: archive.read(name) for name in names}
    manifest = json.loads(data.pop("manifest.json"))
    if (not isinstance(manifest, dict) or type(manifest.get("version")) is not int
            or manifest["version"] != 1 or manifest.get("files") !=
            {name: checksum(content) for name, content in data.items()}):
        raise ValueError("Backup checksum mismatch")
    if "session.json" in data:
        validate_session_payload(data["session.json"])
    if "profile.json" in data:
        validate_profile_payload(data["profile.json"])
    if "notes.json" in data:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.json"
            path.write_bytes(data["notes.json"])
            Memory(Path(folder) / "validate.sqlite3").import_file(path)
    return data


def inspect_backup(source):
    """Validate a backup and summarize it without creating a restore destination."""
    data = read_backup(source)
    result = {"version": 1, "files": sorted(data)}
    if "session.json" in data:
        session = json.loads(data["session.json"])
        result["messages"] = len(session["messages"])
    if "notes.json" in data:
        result["notes"] = len(json.loads(data["notes.json"])["notes"])
    if "profile.json" in data:
        profile = validate_profile_payload(data["profile.json"])
        result["profile_settings"] = sorted(profile)
        result["machine_paths"] = sorted(k for k in (
            "memory_db", "route_config", "index_db", "session", "root") if k in profile)
    return result


def restore_backup(source, destination):
    data = read_backup(source)
    target = Path(destination)
    target.mkdir(parents=False, exist_ok=False)
    written = []
    try:
        for name, content in data.items():
            path = target / name
            with path.open("xb") as stream:
                written.append(path)
                stream.write(content)
    except Exception as failure:
        for path in written:
            try:
                path.unlink(missing_ok=True)
            except OSError as error:
                failure.add_note(f"Could not remove {path}: {error}")
        try:
            target.rmdir()
        except OSError as error:
            failure.add_note(f"Restore directory retained: {error}")
        raise
    return sorted(data)
