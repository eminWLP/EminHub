"""Review multiple single-file suggestions before applying changes."""
from .suggest import suggest
from .workspace import digest
import stat
import tempfile
import json
from pathlib import Path
from .checkpoint import create_checkpoint, write_journal


def propose_batch(workspace, provider, model, paths, instruction):
    if not isinstance(paths, list) or not 1 <= len(paths) <= 5:
        raise ValueError("Select 1 to 5 files")
    resolved = [workspace.path(path) for path in paths]
    if len(set(resolved)) != len(resolved):
        raise ValueError("Duplicate file paths")
    return [suggest(workspace, provider, model, path, instruction) for path in paths]


def select_changes(proposals, selection):
    """Parse one-based review numbers, preserving the displayed application order."""
    fields = [field.strip() for field in selection.split(",")]
    allowed = {str(i) for i, proposal in enumerate(proposals, 1) if proposal.diff}
    if not set(fields) <= allowed or len(fields) != len(set(fields)):
        raise ValueError("Select distinct numbers of changed files from the preview")
    return [proposal for i, proposal in enumerate(proposals, 1) if str(i) in fields]


def apply_batch(workspace, proposals, *, approved=False):
    if not approved:
        raise PermissionError("Approve the displayed changes first")
    if not 1 <= len(proposals) <= 5:
        raise ValueError("Invalid proposal count")
    paths = [workspace.path(proposal.relative) for proposal in proposals]
    if len(set(paths)) != len(paths):
        raise ValueError("Duplicate file paths")
    # Check every source before starting. Each individual write checks again.
    originals = {}
    for proposal in proposals:
        path = workspace.path(proposal.relative)
        if not path.parent.is_dir():
            raise ValueError("Parent directory does not exist: " + proposal.relative)
        if proposal.diff and path.exists() and not path.stat().st_mode & stat.S_IWUSR:
            raise PermissionError("Source file is read-only: " + proposal.relative)
        original = workspace.read_bytes(proposal.relative)
        originals[proposal.relative] = original
        if digest(original) != proposal.before_hash:
            raise ValueError("File changed since review: " + proposal.relative)
        if workspace.propose(proposal.relative, proposal.replacement) != proposal:
            raise ValueError("Proposal changed: " + proposal.relative)
    # Persist originals before any write so an interrupted process can be recovered.
    changed = [p for p in proposals if p.diff]
    if not changed:
        return []
    recovery_dir = Path(tempfile.mkdtemp(prefix="eminhub-recovery-")).resolve()
    if recovery_dir.is_relative_to(workspace.root):
        recovery_dir.rmdir()
        raise ValueError("Recovery directory must be outside the workspace")
    backup = recovery_dir / "originals.json"
    journal = recovery_dir / "journal.json"
    existing = [p.relative for p in changed if originals[p.relative] is not None]
    try:
        if existing:
            create_checkpoint(workspace, existing, backup)
            saved = json.loads(backup.read_text(encoding="utf-8"))
            if any(entry["sha256"] != digest(originals[entry["path"]]) for entry in saved["files"]):
                raise ValueError("Source changed while creating recovery backup")
        write_journal(workspace, changed, originals, journal)
    except Exception:
        if journal.exists():
            journal.unlink()
        if backup.exists():
            backup.unlink()
        recovery_dir.rmdir()
        raise
    applied = []
    for proposal in proposals:
        if proposal.diff:
            try:
                workspace.apply(proposal, approved=True)
            except (OSError, ValueError) as exc:
                restored, unresolved = [], []
                for relative in reversed(applied):
                    previous = originals[relative]
                    written = next(p for p in proposals if p.relative == relative)
                    if previous is None:
                        unresolved.append(relative)
                        continue
                    try:
                        if digest(workspace.read_bytes(relative)) != digest(written.replacement.encode("utf-8")):
                            raise ValueError("File changed after application")
                        rollback = workspace.propose(relative, previous.decode("utf-8"))
                        if rollback.before_hash != digest(written.replacement.encode("utf-8")):
                            raise ValueError("File changed while preparing rollback")
                        workspace.apply(rollback, approved=True)
                        restored.append(relative)
                    except (OSError, ValueError):
                        unresolved.append(relative)
                raise RuntimeError("Batch stopped: " + str(exc) + "; restored " + repr(restored)
                                   + "; review manually " + repr(unresolved)
                                   + "; recovery directory " + str(recovery_dir)) from exc
            applied.append(proposal.relative)
    if backup.exists():
        backup.unlink()
    journal.unlink()
    recovery_dir.rmdir()
    return applied
