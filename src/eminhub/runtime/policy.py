"""Checks only. No process execution or implicit write approval."""
from enum import StrEnum
from pathlib import Path
from ..workspace import Workspace


class SandboxMode(StrEnum):
    READ_ONLY = "read-only"
    WORKSPACE_WRITE = "workspace-write"


class ApprovalPolicy(StrEnum):
    ON_REQUEST = "on-request"
    NEVER = "never"


PROTECTED_PATHS = {".git", ".agents", ".codex", ".aws", ".env", "memory"}
COMMANDS = {("python", "-m", "unittest"), ("pytest",), ("git", "status"),
            ("git", "diff"), ("eminhub", "doctor")}


def allowed(argv):
    return isinstance(argv, (list, tuple)) and all(isinstance(a, str) for a in argv) and tuple(argv) in COMMANDS


def write_path(root, name, mode=SandboxMode.READ_ONLY):
    if mode != SandboxMode.WORKSPACE_WRITE:
        raise ValueError("Read-only workspace")
    ws = Workspace(root)
    path = ws.path(name)
    for part in (*Path(name).parts, *path.relative_to(ws.root).parts):
        if part.casefold() in PROTECTED_PATHS:
            raise ValueError("Protected path")
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError("Expected a single regular file")
    return path
