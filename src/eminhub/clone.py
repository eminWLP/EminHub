"""Portable, explicit local contracts for Codex and Antigravity."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import zipfile
from .workspace import Workspace, display_diff
from .batch import apply_batch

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

PUBLIC_INDEX = b"# Memory index\nRead only relevant topics. Personal topics stay local.\n"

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

def audit_data(data):
    issues = []
    for name in REQUIRED:
        if name not in data:
            issues.append("Missing " + name)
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
            for heading in ("When to use", "Steps", "Checkpoints", "Known errors", "Delivery"):
                sections = re.findall(r"(?ms)^## " + heading + r"[ \t]*\n(.*?)(?=^## |\Z)", text)
                if len(sections) != 1 or not sections[0].strip():
                    issues.append(name + ": invalid " + heading)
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
            for heading in ("Rule", "Reason", "Application"):
                sections = re.findall(r"(?ms)^## " + heading + r"[ \t]*\n(.*?)(?=^## |\Z)", text)
                if len(sections) != 1 or not sections[0].strip():
                    issues.append(name + ": invalid " + heading)
    for name in data:
        if name.startswith("memory/") and name != "memory/index.md" and name[7:] not in indexed:
            issues.append("Unindexed memory topic " + name)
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

def export(root, output, approved=False, expected_snapshot=None):
    if not approved:
        raise PermissionError("Review the file list and approve export")
    data, manifest, fingerprint = share_snapshot(root)
    if expected_snapshot is not None and expected_snapshot != fingerprint:
        raise ValueError("Public files changed. Review the export again.")
    target = Path(output).resolve()
    if target.is_relative_to(Path(root).resolve()):
        raise ValueError("Export outside workspace")
    with target.open("xb") as stream:
        try:
            with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("manifest.json", json.dumps(manifest))
                for name, raw in data.items():
                    archive.writestr(name, raw)
        except Exception:
            stream.close()
            target.unlink(missing_ok=True)
            raise
    return list(data)

def restore(source, destination, approved=False):
    if not approved:
        raise PermissionError("Approve import first")
    target = Path(destination).resolve()
    if target.exists():
        raise FileExistsError(target)
    if Path(source).stat().st_size > 12 * MAX_FILE:
        raise ValueError("Archive too large")
    with zipfile.ZipFile(source) as archive:
        entries = archive.infolist()
        names = [e.filename for e in entries]
        if (len(names) > MAX_FILES + 1 or len(names) != len(set(names)) or "manifest.json" not in names
                or sum(e.file_size for e in entries if e.filename != "manifest.json") > MAX_TOTAL
                or any(e.file_size > MAX_FILE or stat.S_ISLNK(e.external_attr >> 16)
                       or e.flag_bits & 1 or e.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                       or (e.filename != "manifest.json" and not allowed(e.filename)) for e in entries)):
            raise ValueError("Invalid archive entries")
        manifest = json.loads(archive.read("manifest.json"))
        data = {name: archive.read(name) for name in names if name != "manifest.json"}
    if not isinstance(manifest, dict) or manifest != {n: hashlib.sha256(v).hexdigest() for n,v in data.items()}:
        raise ValueError("Archive checksum mismatch")
    if (any(n.startswith("memory/") and n != "memory/index.md" for n in data)
            or data.get("memory/index.md") != PUBLIC_INDEX or not audit_data(data)["ok"]):
        raise ValueError("Invalid or sensitive archive")
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".eminhub-restore-") as temporary:
        staging = Path(temporary) / "workspace"
        staging.mkdir()
        for name, raw in data.items():
            path = staging / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
        if target.exists():
            raise FileExistsError(target)
        staging.rename(target)
    return list(data)

def memory_proposal(root, topic, rule, reason, application, approved=False):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", topic) or topic == "index":
        raise ValueError("Invalid topic")
    if any(not v.strip() or len(v) > 2000 for v in (rule, reason, application)):
        raise ValueError("Provide a rule, reason and application")
    ws = Workspace(root)
    path = "memory/" + topic + ".md"
    body = ("# " + topic + "\n\nSummary: " + rule.splitlines()[0][:160] +
            "\n\n## Rule\n" + rule + "\n\n## Reason\n" + reason +
            "\n\n## Application\n" + application + "\n")
    previous = ws.read_bytes(path)
    if previous is not None:
        body = previous.decode("utf-8")
        for heading, value in (("Rule", rule), ("Reason", reason), ("Application", application)):
            pattern = r"(?ms)(^## " + heading + r"\s*\n).*?(?=^## |\Z)"
            if len(re.findall(pattern, body)) != 1:
                raise ValueError("Existing topic needs one section named " + heading)
            body = re.sub(pattern, lambda m: m.group(1) + value + "\n\n", body)
    if SECRET.search(body):
        raise ValueError("Possible secret")
    index = ws.read("memory/index.md")
    proposals = [ws.propose(path, body)]
    from .workspace import digest
    if proposals[0].before_hash != digest(previous):
        raise ValueError("Topic changed while preparing the review")
    entry = "- [" + topic + "](" + topic + ".md) - " + rule.splitlines()[0][:160]
    pattern = r"(?m)^- \[[^\n]*?\]\(" + re.escape(topic) + r"\.md\)[^\n]*$"
    updated = index if re.search(pattern, index) else index.rstrip() + "\n" + entry + "\n"
    if updated != index:
        proposals.append(ws.propose_from_snapshot("memory/index.md", updated, index))
    for p in proposals:
        print(display_diff(p.diff))
    if approved:
        apply_batch(ws, proposals, approved=True)
    return proposals

def context_pack(root, topics=(), skills=()):
    """Build a bounded, inspectable context for any model or agent."""
    ws = Workspace(root)
    paths = ["AGENTS.md", "memory/index.md"]
    for topic in topics:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", topic) or topic == "index":
            raise ValueError("Invalid topic")
        paths.append("memory/" + topic + ".md")
    for skill in skills:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", skill):
            raise ValueError("Invalid skill")
        paths.append("skills/" + skill + "/SKILL.md")
    if len(paths) > 10:
        raise ValueError("Select at most eight topics and skills")
    result = []
    for path in dict.fromkeys(paths):
        content = PUBLIC_INDEX.decode("utf-8") if path == "memory/index.md" else ws.read(path)
        if SECRET.search(content):
            raise ValueError("Possible secret in " + path)
        result.append({"path": path, "content": content})
    from .chat import validate_context
    return validate_context({"files": result})

def record_repetition(root, task, approved=False):
    """Track explicit mechanical task repetitions in the ignored workspace."""
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", task):
        raise ValueError("Invalid task identifier")
    ws = Workspace(root)
    path = "workspaces/.repetitions.json"
    raw = ws.read_bytes(path)
    counts = json.loads(raw) if raw is not None else {}
    if not isinstance(counts, dict) or len(counts) > 1000 or any(
            not isinstance(k, str) or type(v) is not int or v < 0 for k, v in counts.items()):
        raise ValueError("Invalid repetition log")
    counts[task] = counts.get(task, 0) + 1
    proposal = ws.propose(path, json.dumps(counts, indent=2) + "\n")
    if approved:
        ws.apply(proposal, approved=True)
    count = counts[task]
    return {"task": task, "count": count, "suggest_script": count >= 3, "saved": approved}

def sync_preview(root):
    """Inspect the configured upstream without contacting a remote."""
    root = Path(root).resolve()
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                              check=True, timeout=30).stdout
    head = git("rev-parse", "HEAD").decode().strip()
    branch = git("symbolic-ref", "--short", "HEAD").decode().strip()
    status = git("status", "--porcelain").decode("utf-8", "replace")
    try:
        upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}").decode().strip()
    except subprocess.CalledProcessError:
        return {"head": head, "branch": branch, "upstream": None, "dirty": bool(status),
                "outgoing_commits": [], "issues": ["Configure a remote branch upstream first"]}
    remote = git("config", "--get", "branch." + branch + ".remote").decode().strip()
    merge = git("config", "--get", "branch." + branch + ".merge").decode().strip()
    if not remote or remote == "." or not merge.startswith("refs/heads/"):
        raise ValueError("Configure a remote branch upstream first")
    urls = git("remote", "get-url", "--push", "--all", remote).decode().splitlines()
    if len(urls) != 1:
        raise ValueError("Exactly one push destination is required")
    upstream_head = git("rev-parse", "--verify", upstream).decode().strip()
    destination_hash = hashlib.sha256(json.dumps(
        [urls[0], remote, merge, upstream_head], ensure_ascii=False).encode()).hexdigest()
    # Scan every outgoing commit, including files deleted in later commits.
    commits = git("rev-list", upstream + "..HEAD").decode().splitlines()
    issues = []
    for commit in commits:
        paths = git("diff-tree", "--root", "-m", "--no-commit-id", "--name-only", "-r", "-z", commit)
        for raw in paths.split(b"\0"):
            if not raw:
                continue
            name = raw.decode("utf-8", "strict")
            parts = PurePosixPath(name.casefold()).parts
            if (any(p.startswith(".env") or p in (".ssh", ".aws", "private") for p in parts)
                    or name.lower().endswith((".pem", ".key", ".pfx", ".sqlite3"))
                    or parts[0] == "memory"
                    or parts[:2] in (("assets", "files"), ("assets", "raw"))
                    or (parts[0] == "workspaces" and name != "workspaces/README.md")):
                issues.append("Private path: " + name)
                continue
            try:
                content = git("show", commit + ":" + name)
                if len(content) > MAX_FILE or SECRET.search(content.decode("utf-8")):
                    issues.append("Sensitive or large file: " + name)
            except (subprocess.CalledProcessError, UnicodeError):
                # Deleted files and binary content require manual review.
                issues.append("Review deleted or binary file: " + name)
    return {"head": head, "branch": branch, "upstream": upstream, "remote": remote,
            "destination": merge, "destination_sha256": destination_hash, "upstream_head": upstream_head,
            "outgoing_commits": commits, "dirty": bool(status),
            "issues": sorted(set(issues))}

def sync_push(root, expected_head, approved=False, expected_destination=None):
    if not approved:
        raise PermissionError("Approve the reviewed push first")
    report = sync_preview(root)
    if (not report.get("upstream") or report["head"] != expected_head or report["dirty"] or report["issues"]
            or report["destination_sha256"] != expected_destination):
        raise ValueError("Repository changed or requires review")
    if not report["outgoing_commits"]:
        return "No outgoing commits"
    base = ["git", "-C", str(Path(root).resolve())]
    ancestry = subprocess.run(base + ["merge-base", "--is-ancestor", report["upstream_head"], expected_head],
                              capture_output=True, timeout=30)
    if ancestry.returncode != 0:
        raise ValueError("Push would not be a fast-forward")
    url = subprocess.run(base + ["remote", "get-url", "--push", "--all", report["remote"]],
                         capture_output=True, check=True, timeout=30).stdout.decode().splitlines()
    if len(url) != 1:
        raise ValueError("Push destination changed")
    binding = hashlib.sha256(json.dumps([url[0], report["remote"], report["destination"],
                                        report["upstream_head"]], ensure_ascii=False).encode()).hexdigest()
    if binding != expected_destination:
        raise ValueError("Push destination changed")
    result = subprocess.run(base + ["push", "--force-with-lease=" + report["destination"] + ":" + report["upstream_head"],
                             "--", url[0], expected_head + ":" + report["destination"]],
                            capture_output=True, text=True, timeout=120, check=True)
    return result.stdout + result.stderr + "\nRefresh the remote tracking branch before the next preview."

def main(argv):
    parser = argparse.ArgumentParser(prog="eminhub clone")
    parser.add_argument("--root", default=".")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("audit")
    init = commands.add_parser("init-memory")
    init.add_argument("--approve", action="store_true")
    adapters = commands.add_parser("adapters", help="Build client skill discovery files in a new folder")
    adapters.add_argument("--output", required=True)
    adapters.add_argument("--approve", action="store_true")
    exp = commands.add_parser("export")
    exp.add_argument("--output", required=True)
    exp.add_argument("--approve", action="store_true")
    exp.add_argument("--snapshot", help="Fingerprint from the reviewed export preview")
    exp.add_argument("--show-content", action="store_true", help="Display the exact local export contents")
    imp = commands.add_parser("import")
    imp.add_argument("--source", required=True)
    imp.add_argument("--destination", required=True)
    imp.add_argument("--approve", action="store_true")
    mem = commands.add_parser("memory")
    for key in ("topic", "rule", "reason", "application"):
        mem.add_argument("--" + key, required=True)
    mem.add_argument("--approve", action="store_true")
    work = commands.add_parser("workspace")
    work.add_argument("--name", required=True)
    work.add_argument("--approve", action="store_true")
    commands.add_parser("sync-preview")
    push = commands.add_parser("sync-push")
    push.add_argument("--expected-head", required=True)
    push.add_argument("--expected-destination", required=True)
    push.add_argument("--approve", action="store_true")
    ctx = commands.add_parser("context")
    ctx.add_argument("--topic", action="append", default=[])
    ctx.add_argument("--skill", action="append", default=[])
    repeat = commands.add_parser("repeat")
    repeat.add_argument("--task", required=True)
    repeat.add_argument("--approve", action="store_true")
    commands.add_parser("tools")
    tool = commands.add_parser("tool-run")
    tool.add_argument("--name", required=True)
    tool.add_argument("--approve", action="store_true")
    tool.add_argument("--media-info", action="store_true")
    tool.add_argument("--strict", action="store_true", help="Require a complete, nonempty asset inventory")
    args = parser.parse_args(argv)
    try:
        if args.action == "audit":
            report = audit(args.root)
            print(json.dumps(report, indent=2, ensure_ascii=False))
            return 0 if report["ok"] else 1
        if args.action == "init-memory":
            print(json.dumps(initialize_memory(args.root, args.approve)))
        elif args.action == "adapters":
            from .adapters import adapter_snapshot, build_adapters
            print(json.dumps(list(adapter_snapshot(args.root)), indent=2))
            if args.approve:
                build_adapters(args.root, args.output, approved=True)
        elif args.action == "export":
            data, _, fingerprint = share_snapshot(args.root)
            print(json.dumps({"files": list(data), "snapshot": fingerprint}, ensure_ascii=False))
            if args.show_content:
                for name, raw in data.items():
                    print("\n--- " + name + " ---\n" + raw.decode("utf-8"))
            if args.approve:
                if args.snapshot != fingerprint:
                    raise ValueError("Review the preview and supply its --snapshot fingerprint")
                print(export(args.root, args.output, True, args.snapshot))
        elif args.action == "import":
            if args.approve:
                print(restore(args.source, args.destination, True))
            else:
                print("Review source and destination before using --approve")
        elif args.action == "memory":
            proposals = memory_proposal(args.root, args.topic, args.rule, args.reason, args.application)
            if args.approve and input("Apply displayed memory change? Type APPLY: ").strip() == "APPLY":
                apply_batch(Workspace(args.root), proposals, approved=True)
        elif args.action == "workspace":
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.name):
                raise ValueError("Invalid workspace name")
            path = Workspace(args.root).path("workspaces/" + args.name)
            print(path)
            if args.approve:
                path.mkdir(exist_ok=False)
                (path / "AGENTS.md").write_text(
                    "# Agent workspace\nRead ../../AGENTS.md. Write only within this directory. "
                    "Preserve shared assets.\n", encoding="utf-8")
        elif args.action == "repeat":
            print(json.dumps(record_repetition(args.root, args.task, args.approve), indent=2))
        elif args.action == "context":
            print(json.dumps(context_pack(args.root, args.topic, args.skill), indent=2, ensure_ascii=False))
        elif args.action == "tools":
            print(json.dumps(json.loads(Workspace(args.root).read("tools/catalog.json")), indent=2))
        elif args.action == "tool-run":
            registry = {"contract-audit": lambda: audit(args.root)}
            from .assets import verify_assets
            registry["asset-verify"] = lambda: verify_assets(args.root, args.media_info, strict=args.strict)
            if args.name not in registry or ((args.media_info or args.strict) and args.name != "asset-verify"):
                raise ValueError("Unknown or unapproved tool")
            catalog = json.loads(Workspace(args.root).read("tools/catalog.json"))
            entries = [item for item in catalog if isinstance(item, dict) and item.get("id") == args.name]
            if (len(entries) != 1 or entries[0].get("path") != TOOL_PATHS[args.name]
                    or entries[0].get("permission") != "read-only"):
                raise ValueError("Tool catalog does not match the registered tool")
            if not args.approve:
                print(f"Read-only {args.name}; use --approve to run")
            else:
                report = registry[args.name]()
                print(json.dumps(report, ensure_ascii=False, indent=2))
                return 0 if report["ok"] else 1
        elif args.action == "sync-preview":
            print(json.dumps(sync_preview(args.root), ensure_ascii=False, indent=2))
        elif args.action == "sync-push":
            print(sync_push(args.root, args.expected_head, args.approve, args.expected_destination))
        return 0
    except (OSError, ValueError, PermissionError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
