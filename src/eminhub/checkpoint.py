"""Explicit local snapshots for recovering reviewed workspace changes."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

MAX_BYTES = 6 * 1024 * 1024


def create_checkpoint(workspace, paths, destination):
    if not isinstance(paths, list) or not 1 <= len(paths) <= 5:
        raise ValueError("Select 1 to 5 files")
    resolved = [workspace.path(path) for path in paths]
    if len(set(resolved)) != len(paths):
        raise ValueError("Duplicate paths")
    target = Path(destination).resolve()
    if target.is_relative_to(workspace.root):
        raise ValueError("Store checkpoints outside the workspace")
    entries = []
    for path in paths:
        data = workspace.read_bytes(path)
        if data is None:
            raise FileNotFoundError(path)
        entries.append({"path": path, "content": data.decode("utf-8"),
                        "sha256": hashlib.sha256(data).hexdigest()})
    raw = json.dumps({"version": 1, "root": str(workspace.root), "files": entries},
                     ensure_ascii=False, indent=2).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ValueError("Checkpoint exceeds size limit")
    # Never replace an existing backup.
    with target.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return target


def restore_proposals(workspace, source):
    with Path(source).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Checkpoint exceeds size limit")
    data = json.loads(raw)
    if (not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1
            or data.get("root") != str(workspace.root) or not isinstance(data.get("files"), list)
            or not 1 <= len(data["files"]) <= 5):
        raise ValueError("Invalid checkpoint or workspace")
    proposals = []
    seen = set()
    for entry in data["files"]:
        if (not isinstance(entry, dict) or not isinstance(entry.get("path"), str)
                or not isinstance(entry.get("content"), str)):
            raise ValueError("Invalid checkpoint entry")
        path = workspace.path(entry["path"])
        if path in seen:
            raise ValueError("Duplicate paths")
        seen.add(path)
        if hashlib.sha256(entry["content"].encode("utf-8")).hexdigest() != entry.get("sha256"):
            raise ValueError("Checkpoint content checksum mismatch")
        proposals.append(workspace.propose(entry["path"], entry["content"]))
    return proposals
