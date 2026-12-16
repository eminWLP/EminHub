"""Verify local media against the asset manifest without network access."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import shutil
import re

from .workspace import Workspace, opened_path


def asset_path(workspace, filename):
    if (not isinstance(filename, str) or not filename or Path(filename).name != filename
            or any(c in filename for c in ("/", "\\", ":"))):
        raise ValueError("Invalid asset filename")
    return workspace.path("assets/files/" + filename)


def file_digest(workspace, relative):
    path = workspace.path(relative)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        before = os.fstat(stream.fileno())
        actual = opened_path(stream.fileno())
        if (not stat.S_ISREG(before.st_mode) or getattr(before, "st_nlink", 1) > 1
                or (actual is not None and actual != path)
                or not os.path.samestat(before, workspace.path(relative).stat())):
            raise ValueError("Asset changed or is linked")
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        after = os.fstat(stream.fileno())
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError("Asset changed during verification")
    return {"sha256": digest.hexdigest(), "bytes": before.st_size}


def _inventory(ws, expected):
    """List direct children only. Never open unregistered files."""
    folder = ws.path("assets/files")
    extras = []
    try:
        entries = os.scandir(folder)
    except FileNotFoundError:
        return extras
    with entries:
        for index, entry in enumerate(entries):
            if index >= 10000:
                raise ValueError("Asset directory exceeds 10000 entries")
            if entry.name not in expected:
                extras.append(entry.name)
    return sorted(extras)


def _probe(path):
    executable = shutil.which("ffprobe")
    if not executable:
        return "ffprobe unavailable"
    try:
        probe = subprocess.run(
            [executable, "-v", "error", "-protocol_whitelist", "file", "-show_entries",
             "format=duration,format_name:stream=codec_name,codec_type,width,height",
             "-of", "json", str(path)], capture_output=True, timeout=30)
        if probe.returncode == 0:
            data = json.loads(probe.stdout)
            if isinstance(data, dict) and data.get("streams"):
                return data
    except subprocess.TimeoutExpired:
        return "probe timed out"
    except (OSError, ValueError):
        pass
    return "probe failed"


def verify_assets(root, media_info=False, *, strict=False):
    ws = Workspace(root)
    manifest = json.loads(ws.read("assets/manifest.json"))
    if not isinstance(manifest, list) or len(manifest) > 10000:
        raise ValueError("Invalid asset manifest")
    results, seen, filenames = [], set(), set()
    for item in manifest:
        if (not isinstance(item, dict) or not isinstance(item.get("id"), str)
                or not item["id"] or item["id"] in seen
                or not isinstance(item.get("sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])):
            raise ValueError("Invalid asset entry")
        seen.add(item["id"])
        path = asset_path(ws, item.get("filename"))
        if item["filename"] in filenames:
            raise ValueError("Duplicate asset filename")
        filenames.add(item["filename"])
        relative = str(path.relative_to(ws.root))
        try:
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError("Expected a regular asset file")
            info = file_digest(ws, relative)
            result = {"id": item["id"], "status": "ok" if info["sha256"] == item["sha256"] else "mismatch",
                      **info}
            if media_info and result["status"] == "ok":
                result["media"] = _probe(path)
            results.append(result)
        except FileNotFoundError:
            results.append({"id": item["id"], "status": "missing"})
    report = {"ok": all(row["status"] == "ok" for row in results), "assets": results,
              "verified_bytes": sum(row["bytes"] for row in results if row["status"] == "ok")}
    if strict:
        report["unregistered"] = _inventory(ws, filenames)
        report["ok"] = bool(results) and report["ok"] and not report["unregistered"]
        if media_info and any(not isinstance(row.get("media"), dict) for row in results):
            report["ok"] = False
    return report
