"""Generate client discovery files from the canonical skills."""
import hashlib
import json
from pathlib import Path
import re
import tempfile

from .workspace import Workspace


def skill_metadata(text, slug):
    match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", text, re.S)
    if not match:
        raise ValueError("Missing skill metadata: " + slug)
    fields = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if not sep or key in fields:
            raise ValueError("Unsupported skill metadata: " + slug)
        fields[key] = value.strip()
    if (fields.get("name") != slug or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
            or len(slug) > 64 or not fields.get("description") or len(fields["description"]) > 1024):
        raise ValueError("Invalid skill metadata: " + slug)
    return fields


def adapter_snapshot(root):
    ws = Workspace(root)
    base = ws.path("skills")
    result = {}
    for path in sorted(base.glob("*/SKILL.md")):
        slug = path.parent.name
        source = "skills/" + slug + "/SKILL.md"
        content = ws.read(source)
        meta = skill_metadata(content, slug)
        # The wrapper delegates all instructions to the canonical source.
        wrapper = ("---\nname: " + json.dumps(slug) + "\ndescription: "
                   + json.dumps(meta["description"], ensure_ascii=False) + "\n---\n\n"
                   + "Read the canonical file `" + source + "` from the repository root. "
                   + "Follow its instructions.\n")
        result[".agents/skills/" + slug + "/SKILL.md"] = wrapper.encode("utf-8")
    if not result:
        raise ValueError("No canonical skills found")
    manifest = {name: hashlib.sha256(raw).hexdigest() for name, raw in result.items()}
    result["manifest.json"] = json.dumps(manifest, indent=2).encode("utf-8")
    return result


def build_adapters(root, destination, approved=False):
    files = adapter_snapshot(root)
    target = Path(destination).resolve()
    if not approved:
        raise PermissionError("Review the generated file list first")
    if target.exists():
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".eminhub-adapters-") as temp:
        stage = Path(temp) / "package"
        stage.mkdir()
        for name, raw in files.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        if target.exists():
            raise FileExistsError(target)
        stage.rename(target)
    return list(files)
