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
    for proposal in proposals:
        path = workspace.path(proposal.relative)
        if not path.parent.is_dir():
            raise ValueError("Parent directory does not exist: " + proposal.relative)
        if proposal.diff and path.exists() and not path.stat().st_mode & stat.S_IWUSR:
            raise PermissionError("Source file is read-only: " + proposal.relative)
        if digest(workspace.read_bytes(proposal.relative)) != proposal.before_hash:
            raise ValueError("File changed since review: " + proposal.relative)
        if workspace.propose(proposal.relative, proposal.replacement) != proposal:
            raise ValueError("Proposal changed: " + proposal.relative)
    applied = []
    for proposal in proposals:
        if proposal.diff:
            try:
                workspace.apply(proposal, approved=True)
            except (OSError, ValueError) as exc:
                raise RuntimeError("Batch stopped after " + repr(applied) + ": " + str(exc)) from exc
            applied.append(proposal.relative)
    return applied
