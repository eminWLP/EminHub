"""Export, restore, context packing, memory proposals, and git sync for digital clone workspaces."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile
import zipfile
from .batch import apply_batch
from .clone_audit import MAX_FILE, MAX_FILES, MAX_TOTAL, PUBLIC_INDEX, SECRET, allowed, audit_data, share_snapshot
from .workspace import Workspace, display_diff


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
    if not isinstance(manifest, dict) or manifest != {n: hashlib.sha256(v).hexdigest() for n, v in data.items()}:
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


def sync_preview(root, *, run_fn=None):
    """Inspect the configured upstream without contacting a remote."""
    runner = run_fn or subprocess.run
    root = Path(root).resolve()

    def git(*args):
        return runner(["git", "-C", str(root), *args], capture_output=True,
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


def sync_push(root, expected_head, approved=False, expected_destination=None, *, run_fn=None):
    if not approved:
        raise PermissionError("Approve the reviewed push first")
    runner = run_fn or subprocess.run
    report = sync_preview(root, run_fn=runner)
    if (not report.get("upstream") or report["head"] != expected_head or report["dirty"] or report["issues"]
            or report["destination_sha256"] != expected_destination):
        raise ValueError("Repository changed or requires review")
    if not report["outgoing_commits"]:
        return "No outgoing commits"
    base = ["git", "-C", str(Path(root).resolve())]
    ancestry = runner(base + ["merge-base", "--is-ancestor", report["upstream_head"], expected_head],
                      capture_output=True, timeout=30)
    if ancestry.returncode != 0:
        raise ValueError("Push would not be a fast-forward")
    url = runner(base + ["remote", "get-url", "--push", "--all", report["remote"]],
                 capture_output=True, check=True, timeout=30).stdout.decode().splitlines()
    if len(url) != 1:
        raise ValueError("Push destination changed")
    binding = hashlib.sha256(json.dumps([url[0], report["remote"], report["destination"],
                                        report["upstream_head"]], ensure_ascii=False).encode()).hexdigest()
    if binding != expected_destination:
        raise ValueError("Push destination changed")
    result = runner(base + ["push", "--force-with-lease=" + report["destination"] + ":" + report["upstream_head"],
                            "--", url[0], expected_head + ":" + report["destination"]],
                    capture_output=True, text=True, timeout=120, check=True)
    return result.stdout + result.stderr + "\nRefresh the remote tracking branch before the next preview."
