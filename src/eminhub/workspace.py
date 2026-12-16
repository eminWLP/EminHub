"""Review and apply text replacements within a selected workspace."""
from dataclasses import dataclass
from pathlib import Path
import difflib
import hashlib
import os
import tempfile

LIMIT = 1024 * 1024

def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None

@dataclass(frozen=True)
class Proposal:
    relative: str
    before_hash: str | None
    replacement: str
    diff: str

class Workspace:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Workspace must be a directory")

    def path(self, relative):
        rel = Path(relative)
        if rel.is_absolute() or not rel.parts or ".." in rel.parts or ":" in str(relative):
            raise ValueError("Invalid relative path")
        path = (self.root / rel).resolve()
        if not path.is_relative_to(self.root) or path == self.root:
            raise ValueError("Path outside workspace")
        protected = {".git", ".ssh", ".aws", ".azure", ".gnupg", ".env", ".venv"}
        resolved_parts = path.relative_to(self.root).parts
        for part in (*rel.parts, *resolved_parts):
            name = part.lower()
            if name in protected or name.startswith(".env.") or name.endswith((".pem", ".key", ".p12", ".pfx")):
                raise ValueError("Protected path")
        return path

    def read_bytes(self, relative):
        path = self.path(relative)
        if not path.exists():
            return None
        if not path.is_file():
            raise ValueError("Expected a regular file")
        with path.open("rb") as stream:
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("File exceeds size limit")
        return data

    def read(self, relative):
        data = self.read_bytes(relative)
        if data is None:
            raise FileNotFoundError(relative)
        return data.decode("utf-8")

    def propose(self, relative, replacement):
        if len(replacement.encode("utf-8")) > LIMIT:
            raise ValueError("Replacement exceeds size limit")
        data = self.read_bytes(relative)
        before = data.decode("utf-8") if data is not None else ""
        diff = "".join(difflib.unified_diff(before.splitlines(keepends=True),
                       replacement.splitlines(keepends=True), fromfile="before/" + relative,
                       tofile="after/" + relative))
        return Proposal(str(relative), digest(data), replacement, diff)

    def apply(self, proposal, *, approved=False):
        if not approved:
            raise PermissionError("Explicit approval required")
        current = self.read_bytes(proposal.relative)
        if digest(current) != proposal.before_hash:
            raise ValueError("File changed since review; create a new proposal")
        path = self.path(proposal.relative)
        if not path.parent.is_dir():
            raise ValueError("Parent directory must already exist")
        fd, temp = tempfile.mkstemp(dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(proposal.replacement.encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, path)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
