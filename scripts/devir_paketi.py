"""Build a local metadata-only handoff. No network or automatic transfer."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from .kontrol import ROOT, LEAK, PRIVATE, git, regular
else:
    from kontrol import ROOT, LEAK, PRIVATE, git, regular

AREAS = {"src", "tests", "desktop", "docs", "skills", "scripts", ".github"}
BLOCK = {"memory", "hafiza", "private", "target", "dist", "build", "node_modules", "__pycache__"}
EXTRA = re.compile(r"(?i)(?:sk-|gh[pousr]_|github_pat_)[\w-]{20,}|(?:bearer|parola|şifre|token)[ :=_-]+\S{8,}")


def safe(value):
    if LEAK.search(value.encode()) or EXTRA.search(value) or not value.isprintable():
        raise ValueError("unsafe metadata")
    return value


def allowed(path):
    parts = path.casefold().split("/")
    return (parts[0] in AREAS or path in ("README.md", "AGENTS.md", "pyproject.toml", ".gitignore")) and not (
        PRIVATE.search(path) or BLOCK.intersection(parts)
        or any(p.startswith(".") and p not in (".github", ".gitignore") for p in parts)
        or Path(path).suffix.lower() not in {".md", ".rs", ".py", ".js", ".css", ".html", ".toml",
                                            ".yml", ".yaml", ".ps1", ".csv", ".lock", ""})


def packet(root, target, verification=None):
    branch = safe(git(root, "symbolic-ref", "--short", "HEAD").decode().strip())
    head = git(root, "rev-parse", "HEAD").decode().strip()
    if not re.fullmatch("[0-9a-f]{40,64}", head):
        raise ValueError("invalid head")
    # Never emit raw Git output, rename sources, patch text or unreviewed paths.
    raw = git(root, "--no-optional-locks", "status", "--porcelain=v1", "-z", "--no-renames", "-uall")
    rows = []
    for entry in filter(None, raw.split(b"\0")):
        path = entry[3:].decode()
        if allowed(path):
            safe(path)
            if len(path) > 240:
                raise ValueError("path too long")
            rows.append((entry[:2].decode("ascii"), path))
    if len(rows) > 100:
        raise ValueError("too many changes")
    tracked = [p for code, p in rows if code != "??"]
    for code, path in rows:
        if code[1] != "D" and code != "D ":
            regular(root, path)
    stat = git(root, "--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv",
               "--no-renames", "--shortstat", "HEAD", "--", *tracked).decode().strip() if tracked else ""
    skills = ["gorev-akisi", "kota-ve-model-yonlendirme"]
    if any(p.startswith(("src/", "desktop/", "tests/", "scripts/")) for _, p in rows):
        skills.append("development")
    if any(p.endswith((".html", ".js", ".css", "gui.py", "_ui.py")) for _, p in rows):
        skills.append("arayuz-kalite")
    return dict(target=target, branch=branch, head=head, status=[f"{c} {p}" for c, p in rows[:20]],
                filtered_count=len(rows), truncated=len(rows) > 20, diff_stat=safe(stat) if stat else None,
                skills=skills, verification=verification or "Bu çalıştırmada kontrol yapılmadı",
                next_step="[Tek adım] → [kabul ölçütü]. Dalı ve dosyaları doğrula, fark varsa dur.")


def main(root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--hedef", choices=("opencode", "antigravity", "codex"), default="opencode")
    parser.add_argument("--kontrol", action="store_true")
    args = parser.parse_args()
    try:
        summary = None
        if args.kontrol:
            check = subprocess.run([sys.executable, "scripts/kontrol.py"], cwd=root,
                                   capture_output=True, timeout=300, check=True)
            match = re.search(rb"OK unittest: (\d+) test, (\d+) ", check.stdout)
            if not match:
                raise ValueError("unknown check")
            summary = dict(exit=0, tests=int(match[1]), skipped=int(match[2]))
        output = json.dumps(packet(root, args.hedef, summary), ensure_ascii=False, indent=2)
        if LEAK.search(output.encode()) or EXTRA.search(output):
            raise ValueError("unsafe output")
        print(output)
        return 0
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Devir durduruldu. Git durumunu, erişimi ve hassas veri olasılığını kontrol et.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
