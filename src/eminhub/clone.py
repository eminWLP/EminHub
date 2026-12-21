"""Portable, explicit local contracts for Codex and Antigravity."""
import argparse
import json
import re
import subprocess
import sys
import zipfile
from .batch import apply_batch
from .clone_audit import (
    MAX_FILE, MAX_FILES, MAX_TOTAL, PUBLIC_INDEX, REQUIRED, ROOT_FILES, SECRET, TOOL_PATHS,
    allowed, audit, audit_data, files, initialize_memory, share_snapshot,
)
from .clone_sync import (
    context_pack, export, memory_proposal, record_repetition, restore,
    sync_preview as _sync_preview, sync_push as _sync_push,
)
from .workspace import Workspace


def sync_preview(root):
    return _sync_preview(root, run_fn=subprocess.run)


def sync_push(root, expected_head, approved=False, expected_destination=None):
    return _sync_push(root, expected_head, approved, expected_destination, run_fn=subprocess.run)


def _build_parser():
    parser = argparse.ArgumentParser(prog="eminhub clone")
    parser.add_argument("--root", default=".")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("audit")
    commands.add_parser("init-memory").add_argument("--approve", action="store_true")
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
    return parser


def _run_action(args):
    action = args.action
    if action == "audit":
        report = audit(args.root)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["ok"] else 1
    if action == "init-memory":
        print(json.dumps(initialize_memory(args.root, args.approve)))
    elif action == "adapters":
        from .adapters import adapter_snapshot, build_adapters
        print(json.dumps(list(adapter_snapshot(args.root)), indent=2))
        if args.approve:
            build_adapters(args.root, args.output, approved=True)
    elif action == "export":
        data, _, fingerprint = share_snapshot(args.root)
        print(json.dumps({"files": list(data), "snapshot": fingerprint}, ensure_ascii=False))
        if args.show_content:
            for name, raw in data.items():
                print("\n--- " + name + " ---\n" + raw.decode("utf-8"))
        if args.approve:
            if args.snapshot != fingerprint:
                raise ValueError("Review the preview and supply its --snapshot fingerprint")
            print(export(args.root, args.output, True, args.snapshot))
    elif action == "import":
        if args.approve:
            print(restore(args.source, args.destination, True))
        else:
            print("Review source and destination before using --approve")
    elif action == "memory":
        proposals = memory_proposal(args.root, args.topic, args.rule, args.reason, args.application)
        if args.approve and input("Apply displayed memory change? Type APPLY: ").strip() == "APPLY":
            apply_batch(Workspace(args.root), proposals, approved=True)
    elif action == "workspace":
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.name):
            raise ValueError("Invalid workspace name")
        path = Workspace(args.root).path("workspaces/" + args.name)
        print(path)
        if args.approve:
            path.mkdir(exist_ok=False)
            (path / "AGENTS.md").write_text(
                "# Agent workspace\nRead ../../AGENTS.md. Write only within this directory. "
                "Preserve shared assets.\n", encoding="utf-8")
    elif action == "repeat":
        print(json.dumps(record_repetition(args.root, args.task, args.approve), indent=2))
    elif action == "context":
        print(json.dumps(context_pack(args.root, args.topic, args.skill), indent=2, ensure_ascii=False))
    elif action == "tools":
        print(json.dumps(json.loads(Workspace(args.root).read("tools/catalog.json")), indent=2))
    elif action == "tool-run":
        from .assets import verify_assets
        registry = {
            "contract-audit": lambda: audit(args.root),
            "asset-verify": lambda: verify_assets(args.root, args.media_info, strict=args.strict),
        }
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
    elif action == "sync-preview":
        print(json.dumps(sync_preview(args.root), ensure_ascii=False, indent=2))
    elif action == "sync-push":
        print(sync_push(args.root, args.expected_head, args.approve, args.expected_destination))
    return 0


def main(argv):
    args = _build_parser().parse_args(argv)
    try:
        return _run_action(args)
    except (OSError, ValueError, PermissionError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
