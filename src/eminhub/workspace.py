"""Review and apply text replacements within a selected workspace."""
from dataclasses import dataclass
from contextlib import contextmanager
from pathlib import Path
import difflib
import hashlib
import os
import stat
import tempfile
import threading
import unicodedata

LIMIT = 1024 * 1024
_WRITE_LOCKS = tuple(threading.RLock() for _ in range(64))


@contextmanager
def lock_windows_writer(path):
    """Serialize cooperating EminHub processes writing the same Windows path."""
    if os.name != "nt":
        yield
        return
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.ReleaseMutex.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    name = "Local\\EminHubWrite-" + hashlib.sha256(os.path.normcase(str(path)).encode("utf-8")).hexdigest()
    handle = kernel.CreateMutexW(None, False, name)
    if not handle:
        raise OSError(ctypes.get_last_error(), "Cannot create workspace write lock")
    acquired = False
    try:
        result = kernel.WaitForSingleObject(handle, 30000)
        if result not in (0, 0x80):
            raise TimeoutError("Cannot acquire workspace write lock")
        acquired = True
        yield
    finally:
        if acquired:
            kernel.ReleaseMutex(handle)
        kernel.CloseHandle(handle)

def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def display_diff(diff):
    """Make control and formatting characters visible during review."""
    result = []
    for char in diff.replace("\r\n", "\n"):
        if char == "\n" or unicodedata.category(char) not in ("Cc", "Cf"):
            result.append(char)
        else:
            result.append("\\u" + format(ord(char), "04x"))
    return "".join(result)


def opened_path(fd):
    """Resolve the actual Windows file handle before reading its contents."""
    if os.name != "nt":
        return None
    import msvcrt
    return final_handle_path(msvcrt.get_osfhandle(fd))


def final_handle_path(handle):
    import ctypes
    from ctypes import wintypes
    function = ctypes.WinDLL("kernel32", use_last_error=True).GetFinalPathNameByHandleW
    function.argtypes = (wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD)
    function.restype = wintypes.DWORD
    buffer = ctypes.create_unicode_buffer(32768)
    size = function(handle, buffer, len(buffer), 0)
    if not size or size >= len(buffer):
        raise OSError(ctypes.get_last_error(), "Cannot verify opened file path")
    value = buffer.value
    if value.startswith("\\\\?\\UNC\\"):
        value = "\\\\" + value[8:]
    elif value.startswith("\\\\?\\"):
        value = value[4:]
    return Path(value)


@contextmanager
def lock_windows_parents(root, parent):
    """Keep reviewed Windows directories from being renamed during a write."""
    if os.name != "nt":
        yield
        return
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL
    handles = []
    current = root
    try:
        for part in (None, *parent.relative_to(root).parts):
            if part is not None:
                current = current / part
            # FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES, SHARE_READ | SHARE_WRITE, OPEN_EXISTING,
            # BACKUP_SEMANTICS | OPEN_REPARSE_POINT.
            handle = create(str(current), 0x81, 0x3, None, 3, 0x02200000, None)
            if handle == wintypes.HANDLE(-1).value:
                raise OSError(ctypes.get_last_error(), "Cannot lock workspace directory")
            handles.append(handle)
            if final_handle_path(handle) != current:
                raise ValueError("Workspace directory changed")
        yield
    finally:
        for handle in reversed(handles):
            close(handle)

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
        if rel.anchor or not rel.parts or ".." in rel.parts or ":" in str(relative):
            raise ValueError("Invalid relative path")
        digits = "123456789¹²³"
        devices = ({"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$", "CLOCK$"}
                   | {"COM" + i for i in digits} | {"LPT" + i for i in digits})
        for part in rel.parts:
            if (part.endswith((".", " ")) or any(ord(c) < 32 or c in '<>"|?*' for c in part)
                    or part.split(".", 1)[0].rstrip(" ").upper() in devices):
                raise ValueError("Invalid Windows path component")
        # Refuse links and Windows junctions even when they point inside the root.
        current = self.root
        for part in rel.parts:
            current = current / part
            try:
                info = current.lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                raise ValueError("Linked paths are not supported")
        path = (self.root / rel).resolve()
        if not path.is_relative_to(self.root) or path == self.root:
            raise ValueError("Path outside workspace")
        protected = {".git", ".ssh", ".aws", ".azure", ".gnupg", ".env", ".envrc", ".venv",
                     ".npmrc", ".pypirc", ".netrc", ".git-credentials", ".kube", ".docker",
                     ".terraform", "gcloud", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519",
                     "id_xmss", "credentials.json", "application_default_credentials.json",
                     "service-account.json", "secrets.json"}
        resolved_parts = path.relative_to(self.root).parts
        for part in (*rel.parts, *resolved_parts):
            name = part.lower()
            if (name in protected or name.startswith(".env.") or name.endswith((".pem", ".key", ".p12", ".pfx", ".tfstate"))
                    or ".tfstate." in name):
                raise ValueError("Protected path")
        return path

    def read_bytes(self, relative):
        path = self.path(relative)
        if not path.exists():
            return None
        if not path.is_file():
            raise ValueError("Expected a regular file")
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            opened = os.fstat(stream.fileno())
            actual = opened_path(stream.fileno())
            if actual is not None and actual != path:
                raise ValueError("Opened file is outside the reviewed path")
            if not stat.S_ISREG(opened.st_mode) or getattr(opened, "st_nlink", 1) > 1:
                raise ValueError("Linked or non-regular files are not supported")
            checked = self.path(relative).stat()
            if not os.path.samestat(opened, checked):
                raise ValueError("File changed while opening")
            data = stream.read(LIMIT + 1)
            if self.path(relative) != path or not os.path.samestat(opened, path.stat()):
                raise ValueError("File changed while reading")
        if len(data) > LIMIT:
            raise ValueError("File exceeds size limit")
        return data

    def read(self, relative):
        data = self.read_bytes(relative)
        if data is None:
            raise FileNotFoundError(relative)
        return data.decode("utf-8")

    def write_path(self, relative):
        path = self.path(relative)
        parts = tuple(part.casefold() for part in path.relative_to(self.root).parts)
        if len(parts) >= 2 and parts[0] == "assets" and parts[1] in ("files", "private", "raw"):
            raise PermissionError("Shared raw assets are read-only")
        return path

    def propose(self, relative, replacement):
        self.write_path(relative)
        if len(replacement.encode("utf-8")) > LIMIT:
            raise ValueError("Replacement exceeds size limit")
        data = self.read_bytes(relative)
        before = data.decode("utf-8") if data is not None else ""
        lines = difflib.unified_diff(before.splitlines(keepends=True),
                                     replacement.splitlines(keepends=True), fromfile="before/" + relative,
                                     tofile="after/" + relative)
        diff = "".join(line if line.endswith(("\n", "\r")) else line + "\n\\ No newline at end of file\n"
                       for line in lines)
        return Proposal(str(relative), digest(data), replacement, diff)

    def propose_from_snapshot(self, relative, replacement, original):
        """Reject an editor snapshot if the file changed after it was opened."""
        proposal = self.propose(relative, replacement)
        if proposal.before_hash != digest(original.encode("utf-8")):
            raise ValueError("File changed since opening; reload before reviewing")
        return proposal

    def apply(self, proposal, *, approved=False):
        if not approved:
            raise PermissionError("Explicit approval required")
        path = self.write_path(proposal.relative)
        # Serialize competing writes in this process, including across Workspace instances.
        with _WRITE_LOCKS[hash(path) % len(_WRITE_LOCKS)], lock_windows_writer(path):
            self._apply_locked(proposal)

    def _apply_locked(self, proposal):
        current = self.read_bytes(proposal.relative)
        if digest(current) != proposal.before_hash:
            raise ValueError("File changed since review; create a new proposal")
        reviewed = self.propose(proposal.relative, proposal.replacement)
        if reviewed != proposal:
            raise ValueError("Proposal does not match the reviewed change")
        path = self.path(proposal.relative)
        if not path.parent.is_dir():
            raise ValueError("Parent directory must already exist")
        with lock_windows_parents(self.root, path.parent):
            if self.path(proposal.relative) != path or digest(self.read_bytes(proposal.relative)) != proposal.before_hash:
                raise ValueError("File changed since review; create a new proposal")
            self._write_locked(proposal, path)

    def _write_locked(self, proposal, path):
        prior_mode = None
        if path.exists():
            prior_mode = stat.S_IMODE(path.stat().st_mode)
            if not prior_mode & stat.S_IWUSR:
                raise PermissionError("Source file is read-only")
        fd, temp = tempfile.mkstemp(dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(proposal.replacement.encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
            if prior_mode is not None:
                os.chmod(temp, prior_mode)
            if self.path(proposal.relative) != path or digest(self.read_bytes(proposal.relative)) != proposal.before_hash:
                raise ValueError("File changed since review; create a new proposal")
            os.replace(temp, path)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
