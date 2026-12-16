"""Review multiple single-file suggestions before applying changes."""
from .suggest import suggest
from .workspace import digest
import stat


def propose_batch(workspace, provider, model, paths, instruction):
    if not isinstance(paths, list) or not 1 <= len(paths) <= 5:
        raise ValueError("Select 1 to 5 files")
    resolved = [workspace.path(path) for path in paths]
    if len(set(resolved)) != len(resolved):
        raise ValueError("Duplicate file paths")
    return [suggest(workspace, provider, model, path, instruction) for path in paths]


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
                                   + "; review manually " + repr(unresolved)) from exc
            applied.append(proposal.relative)
    return applied
