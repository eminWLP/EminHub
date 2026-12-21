"""Allowlist, inventory, memory bootstrap, and contract audit for digital clone workspaces."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from .batch import apply_batch
from .workspace import Workspace

MAX_FILE = 1024 * 1024
MAX_TOTAL = 10 * MAX_FILE
MAX_FILES = 200
TOOL_PATHS = {"contract-audit": "tools/contract_audit.py", "asset-verify": "tools/asset_verify.py"}
ROOT_FILES = ("AGENTS.md", "memory/index.md", "assets/manifest.json")
REQUIRED = ROOT_FILES + ("skills/development/SKILL.md", "skills/memory-review/SKILL.md",
                         "skills/portability/SKILL.md", "tools/catalog.json",
                         "tools/contract_audit.py", "assets/README.md", "workspaces/README.md",
                         "templates/memory/index.md", "templates/memory/identity.md",
                         "templates/memory/preferences.md")
SECRET = re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16})\b|(?im:^[ \t]*(?:api[_-]?key|password|token|secret)\s*[:=]\s*[^\s#]{8,})")
PUBLIC_INDEX = b"# Memory index\nRead only relevant topics. Personal topics stay local.\n"


def allowed(name):
    if not isinstance(name, str) or "\\" in name or ":" in name:
        return False
    p = PurePosixPath(name)
    reserved = {"con", "prn", "aux", "nul", "conin$", "conout$"}
    reserved.update(prefix + str(i) for prefix in ("com", "lpt") for i in range(1, 10))
    if any(part.split(".")[0].lower() in reserved for part in p.parts):
        return False
    if p.is_absolute() or str(p) != name or any(x in (".", "..") or x.startswith(".") for x in p.parts):
        return False
    return name in ROOT_FILES or name in ("tools/catalog.json", "tools/README.md") or bool(re.fullmatch(
        r"templates/memory/(?:index|identity|preferences)\.md", name) or re.fullmatch(
        r"(?:memory/[a-z0-9-]+\.md|skills/[a-z0-9-]+/SKILL\.md|tools/[a-z0-9_-]+\.(?:md|py)|assets/README\.md|workspaces/README\.md)", name))


def files(root, public_only=False):
    ws = Workspace(root)
    names = set(ROOT_FILES) | {"tools/README.md", "assets/README.md", "workspaces/README.md", "tools/catalog.json"}
    names.update("templates/memory/" + name + ".md" for name in ("index", "identity", "preferences"))
    for folder, pattern in (("memory", "*.md"), ("skills", "*/SKILL.md"), ("tools", "*.py")):
        if public_only and folder == "memory":
            continue
        base = ws.path(folder)
        if base.is_dir():
            for path in base.glob(pattern):
                names.add(path.relative_to(ws.root).as_posix())
                if len(names) > MAX_FILES:
                    raise ValueError("Workspace exceeds file count limit")
    result = {}
    total = 0
    for name in sorted(names):
        if not allowed(name):
            continue
        if public_only and name.startswith("memory/"):
            if name == "memory/index.md":
                result[name] = PUBLIC_INDEX
            continue
        data = ws.read_bytes(name)
        if data is not None:
            if len(data) > MAX_FILE:
                raise ValueError("File too large: " + name)
            total += len(data)
            if total > MAX_TOTAL:
                raise ValueError("Workspace exceeds size limit")
            result[name] = data
    return result


def initialize_memory(root, approved=False):
    """Create a fresh local memory from public templates without replacing existing notes."""
    ws = Workspace(root)
    names = ("index", "identity", "preferences")
    contents = {name: ws.read("templates/memory/" + name + ".md") for name in names}
    directory = ws.path("memory")
    if directory.exists():
        existing = list(directory.iterdir())
        if existing and not (len(existing) == 1 and existing[0].name == "index.md"
                             and ws.read_bytes("memory/index.md") == PUBLIC_INDEX):
            raise ValueError("Memory already exists. Keep or review it manually.")
    if not approved:
        return list(contents)
    directory.mkdir(exist_ok=True)
    proposals = [ws.propose("memory/" + name + ".md", text) for name, text in contents.items()]
    apply_batch(ws, proposals, approved=True)
    return list(contents)


def audit(root):
    return audit_data(files(root))


def _check_sections(text, name, headings, issues):
    for heading in headings:
        sections = re.findall(r"(?ms)^## " + heading + r"[ \t]*\n(.*?)(?=^## |\Z)", text)
        if len(sections) != 1 or not sections[0].strip():
            issues.append(name + ": invalid " + heading)


def _audit_manifest(data, issues):
    try:
        manifest = json.loads(data.get("assets/manifest.json", b"[]"))
        if not isinstance(manifest, list):
            raise ValueError()
        ids = set()
        for item in manifest:
            if (not isinstance(item, dict) or set(item) - {"id", "filename", "sha256", "location"}
                    or not isinstance(item.get("id"), str) or not item["id"]
                    or not isinstance(item.get("filename"), str) or not item["filename"]
                    or not re.fullmatch(r"[0-9a-f]{64}", item.get("sha256", ""))
                    or "?" in str(item.get("location", ""))):
                raise ValueError()
            if item["id"] in ids or Path(item["filename"]).name != item["filename"] or "\\" in item["filename"]:
                raise ValueError()
            ids.add(item["id"])
            location = item.get("location")
            if location is not None:
                from urllib.parse import urlsplit
                url = urlsplit(location)
                if url.scheme != "https" or not url.hostname or url.username or url.password or url.fragment:
                    raise ValueError()
    except (ValueError, TypeError):
        issues.append("Invalid asset manifest")


def _audit_catalog(data, issues):
    try:
        catalog = json.loads(data.get("tools/catalog.json", b"[]"))
        if not isinstance(catalog, list):
            raise ValueError()
        seen = set()
        for item in catalog:
            if (not isinstance(item, dict) or set(item) != {"id", "path", "description", "permission"}
                    or not isinstance(item["id"], str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", item["id"])
                    or not isinstance(item["description"], str) or not item["description"].strip()
                    or not isinstance(item["path"], str) or not item["path"].startswith("tools/")
                    or TOOL_PATHS.get(item["id"]) != item["path"]
                    or item["id"] in seen or item["path"] not in data
                    or item["permission"] != "read-only"):
                raise ValueError()
            seen.add(item["id"])
        if seen != set(TOOL_PATHS):
            raise ValueError()
    except (TypeError, ValueError):
        issues.append("Invalid tool catalog")


def audit_data(data):
    issues = ["Missing " + name for name in REQUIRED if name not in data]
    indexed = set()
    for name, raw in data.items():
        try:
            text = raw.decode("utf-8").replace("\r\n", "\n")
        except UnicodeDecodeError:
            issues.append("Invalid UTF-8 in " + name)
            continue
        if SECRET.search(text):
            issues.append("Possible secret in " + name)
        if name.startswith("skills/") and name.endswith("/SKILL.md"):
            from .adapters import skill_metadata
            try:
                skill_metadata(text, name.split("/")[1])
            except ValueError as exc:
                issues.append(str(exc))
            _check_sections(text, name, ("When to use", "Steps", "Checkpoints", "Known errors", "Delivery"), issues)
        if name == "memory/index.md":
            for target in re.findall(r"\]\(([^)]+)\)", text):
                if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*\.md", target) or target == "index.md":
                    issues.append("Invalid memory link " + target)
                elif target in indexed:
                    issues.append("Duplicate memory link " + target)
                elif "memory/" + target not in data:
                    issues.append("Missing memory topic " + target)
                indexed.add(target)
        elif name.startswith("memory/"):
            if not re.search(r"(?m)^Summary:\s*\S.+$", text):
                issues.append(name + ": missing summary")
            _check_sections(text, name, ("Rule", "Reason", "Application"), issues)
    for name in data:
        if name.startswith("memory/") and name != "memory/index.md" and name[7:] not in indexed:
            issues.append("Unindexed memory topic " + name)
    _audit_manifest(data, issues)
    _audit_catalog(data, issues)
    return {"files": list(data), "issues": issues, "ok": not issues}


def share_snapshot(root):
    """Read the exact public bytes once. Personal memory is never included."""
    data = files(root, public_only=True)
    report = audit_data(data)
    if not report["ok"]:
        raise ValueError("Audit failed: " + repr(report["issues"]))
    if sum(map(len, data.values())) > MAX_TOTAL:
        raise ValueError("Workspace export exceeds size limit")
    manifest = {name: hashlib.sha256(raw).hexdigest() for name, raw in data.items()}
    fingerprint = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    return data, manifest, fingerprint
