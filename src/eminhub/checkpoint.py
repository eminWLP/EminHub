"""Explicit local snapshots for recovering reviewed workspace changes."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
from .workspace import digest

MAX_BYTES = 6 * 1024 * 1024

def write_journal(workspace, proposals, originals, destination):
    """Persist the reviewed before and after hashes before any batch write."""
    entries = [{"path": p.relative, "before": originals[p.relative].decode("utf-8")
                if originals[p.relative] is not None else None,
                "after_sha256": digest(p.replacement.encode("utf-8"))}
               for p in proposals if p.diff]
    raw = json.dumps({"version": 1, "root": str(workspace.root), "entries": entries},
                     ensure_ascii=False).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ValueError("Recovery journal exceeds size limit")
    with Path(destination).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def review_journal(workspace, source):
    """Prepare only safe reversions. Newly created files require manual review."""
    with Path(source).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Recovery journal exceeds size limit")
    data = json.loads(raw)
    if (not isinstance(data, dict) or set(data) != {"version", "root", "entries"}
            or type(data["version"]) is not int or data["version"] != 1
            or data["root"] != str(workspace.root) or not isinstance(data["entries"], list)
            or not 1 <= len(data["entries"]) <= 5):
        raise ValueError("Invalid recovery journal or workspace")
    proposals, manual, seen = [], [], set()
    for entry in data["entries"]:
        if (not isinstance(entry, dict) or set(entry) != {"path", "before", "after_sha256"}
                or not isinstance(entry["path"], str)
                or (entry["before"] is not None and not isinstance(entry["before"], str))
                or not isinstance(entry["after_sha256"], str) or len(entry["after_sha256"]) != 64):
            raise ValueError("Invalid recovery entry")
        path = workspace.path(entry["path"])
        if path in seen:
            raise ValueError("Duplicate recovery path")
        seen.add(path)
        current = workspace.read_bytes(entry["path"])
        before = entry["before"]
        if current == (before.encode("utf-8") if before is not None else None):
            continue
        if digest(current) != entry["after_sha256"] or before is None:
            manual.append(entry["path"])
            continue
        proposal = workspace.propose(entry["path"], before)
        if proposal.before_hash != entry["after_sha256"]:
            manual.append(entry["path"])
        else:
            proposals.append(proposal)
    return proposals, manual

def pending_journals(workspace):
    """Find bounded recovery records for this workspace in the temporary directory."""
    found = []
    for path in Path(tempfile.gettempdir()).glob("eminhub-recovery-*/journal.json"):
        if len(found) >= 100:
            break
        try:
            if path.is_symlink() or path.parent.is_symlink():
                continue
            with path.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            if len(raw) <= MAX_BYTES and json.loads(raw).get("root") == str(workspace.root):
                found.append(str(path))
        except (OSError, ValueError, AttributeError, RecursionError):
            continue
    return found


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
