"""EminHub command line."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
from .ollama import Ollama
from .chat import Chat, validate_context
from .workspace import Workspace, display_diff
from .knowledge import search, search_status, list_files
from .memory import Memory
from .routing import Router
from .assistant import ResearchAssistant, evidence_summary
from .semantic import SemanticIndex
from .suggest import suggest
from .context import compact_notes, with_relevant_notes, file_context
from .searx import Searx
from .profile import apply_profile, configure_profile, default_profile
from .batch import propose_batch, apply_batch, select_changes
from .hybrid import hybrid_status
from .evaluate import evaluate
from .checkpoint import create_checkpoint, restore_proposals, review_journal, pending_journals

def _review_batch(workspace, proposals, args, label="Applied:"):
    for number, proposal in enumerate(proposals, 1):
        print(f"[{number}] {json.dumps(proposal.relative)}")
        print(display_diff(proposal.diff or ("No changes: " + proposal.relative)))
    if args.dry_run or not any(p.diff for p in proposals):
        return
    if args.select:
        selection = input("File numbers (e.g. 1,3) or Enter to cancel: ").strip()
        if not selection:
            print("Cancelled")
            return
        proposals = select_changes(proposals, selection)
    print("Selected:", json.dumps([p.relative for p in proposals if p.diff]))
    if input("Apply selected changes? Type APPLY: ").strip() != "APPLY":
        print("Cancelled")
        return
    print(label, json.dumps(apply_batch(workspace, proposals, approved=True)))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "clone":
        from .clone import main as clone_main
        sys.exit(clone_main(sys.argv[2:]))
    parser = argparse.ArgumentParser(prog="eminhub")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    commands = parser.add_subparsers(dest="command", required=True)
    from . import handoff
    handoff.register(commands)
    from . import metrics
    metrics.register(commands)
    status_command = commands.add_parser("status")
    status_command.add_argument("--details", action="store_true", help="Show local model capabilities")
    launch_command = commands.add_parser("launch", help="Open the desktop using the default profile")
    launch_command.add_argument("--profile", help="Use a specific startup profile")
    setup = commands.add_parser("configure", help="Create a local startup profile")
    setup.add_argument("--profile", help="Destination profile path")
    setup.add_argument("--model", help="Installed Ollama model")
    setup.add_argument("--language", choices=("en", "tr"), default="tr")
    setup.add_argument("--with-notes", action="store_true", help="Enable local notes")
    setup.add_argument("--save-session", action="store_true", help="Automatically save chat locally")
    setup.add_argument("--force", action="store_true", help="Replace an existing profile")
    doctor = commands.add_parser("doctor", help="Check the local environment")
    doctor.add_argument("--root")
    doctor.add_argument("--index-db")
    doctor.add_argument("--model", help="Run a local chat inference check with this model")
    doctor.add_argument("--embedding-model", help="Run a local embedding inference check")
    doctor.add_argument("--desktop", action="store_true", help="Verify that a Tk window can be created")
    doctor.add_argument("--share-preview", action="store_true", help="Show only privacy-filtered diagnostic fields")
    smoke = commands.add_parser("smoke", help="Run opt-in local Ollama end-to-end checks")
    smoke.add_argument("--model", required=True)
    smoke.add_argument("--embedding-model")
    for name in ("chat", "gui"):
        commands.add_parser(name).add_argument("--model")
        commands.choices[name].add_argument("--profile", help="Load local startup settings from JSON")
    for command in (smoke, commands.choices["chat"], commands.choices["gui"]):
        command.add_argument("--think", action=argparse.BooleanOptionalAction, default=None,
                             help="Request thinking on or off for this launch (model default if omitted)")
    commands.choices["chat"].add_argument("--root", help="Workspace for /attach and /find")
    commands.choices["chat"].add_argument("--memory-db", help="Enable local note commands")
    commands.choices["chat"].add_argument("--auto-memory", action="store_true", help="Attach relevant notes to each message")
    commands.choices["chat"].add_argument("--session", help="Resume and save a chat at this JSON path")
    commands.choices["chat"].add_argument("--stream", action="store_true", help="Display replies as they arrive")
    commands.choices["gui"].add_argument("--memory-db", help="Enable local notes")
    commands.choices["gui"].add_argument("--session", help="Resume and autosave desktop chat at this JSON path")
    commands.choices["gui"].add_argument("--stream", action="store_true", help="Display replies as they arrive")
    commands.choices["gui"].add_argument("--language", choices=("en", "tr"), help="Desktop interface language")
    commands.choices["gui"].add_argument("--auto-memory", action="store_true", help="Attach relevant notes to each message")
    commands.choices["gui"].add_argument("--route-config", help="Route messages using a local JSON model map")
    commands.choices["gui"].add_argument("--index-db", help="Optional local semantic index for research")
    commands.choices["gui"].add_argument("--searx-url", help="Optional loopback SearxNG instance")
    commands.choices["gui"].add_argument("--embedding-model", help="Model used to build the index")
    commands.choices["chat"].add_argument("--route-config", help="Route messages using a local JSON model map")
    route = commands.add_parser("route", help="Preview model selection")
    route.add_argument("--config", required=True)
    route.add_argument("message")
    ask = commands.add_parser("ask", help="Review local research steps and answer a question")
    ask.add_argument("question")
    ask.add_argument("--root", help="Workspace to search")
    ask.add_argument("--memory-db", help="Local notes to search")
    ask.add_argument("--model", required=True)
    ask.add_argument("--index-db", help="Optional local semantic index")
    ask.add_argument("--embedding-model", help="Model used when building the semantic index")
    ask.add_argument("--searx-url", help="Optional loopback SearxNG instance")
    ask.add_argument("--rounds", type=int, choices=(1, 2, 3), default=1,
                     help="Maximum research rounds, each requiring approval")
    web = commands.add_parser("web", help="Search a user-run local SearxNG instance")
    web.add_argument("query")
    web.add_argument("--searx-url", default="http://127.0.0.1:8080")
    semantic = commands.add_parser("index", help="Build, inspect or search a local embedding index")
    semantic.add_argument("action", choices=("build", "rebuild", "query", "status"))
    semantic.add_argument("--root", required=True)
    semantic.add_argument("--database", required=True)
    semantic.add_argument("--model", required=True, help="Installed Ollama embedding model")
    semantic.add_argument("--text", help="Question for query action")
    hybrid = commands.add_parser("hybrid", help="Combine text and semantic search")
    hybrid.add_argument("--root", required=True)
    hybrid.add_argument("--database", required=True)
    hybrid.add_argument("--model", required=True)
    hybrid.add_argument("--limit", type=int, default=10)
    hybrid.add_argument("--status", action="store_true", help="Include lexical coverage and merge counts")
    hybrid.add_argument("query")
    evaluation = commands.add_parser("evaluate", help="Measure workspace retrieval quality")
    evaluation.add_argument("--root", required=True)
    evaluation.add_argument("--cases", required=True)
    evaluation.add_argument("--limit", type=int, default=5)
    evaluation.add_argument("--index-db")
    evaluation.add_argument("--model", help="Embedding model for hybrid evaluation")
    evaluation.add_argument("--compare", action="store_true", help="Compare text and hybrid retrieval")
    mcp = commands.add_parser("mcp")
    mcp.add_argument("--root", required=True)
    symbols = commands.add_parser("symbols", help="Locate Python definitions, imports and candidate calls")
    symbols.add_argument("--root", required=True)
    symbols.add_argument("symbol")
    symbols.add_argument("--limit", type=int, default=50)
    document = commands.add_parser("document-read", help="Extract selected DOCX or PDF locally")
    document.add_argument("--root", required=True)
    document.add_argument("path")
    document.add_argument("--query", help="Search selected document and show up to 20 passages")
    find = commands.add_parser("search")
    find.add_argument("--root", required=True)
    find.add_argument("query")
    find.add_argument("--limit", type=int, default=20)
    find.add_argument("--ranked", action="store_true", help="Rank lines by query terms")
    find.add_argument("--status", action="store_true", help="Include scan limits and skipped counts")
    files = commands.add_parser("files", help="List eligible workspace files")
    files.add_argument("--root", required=True)
    files.add_argument("--limit", type=int, default=100)
    session_command = commands.add_parser("session", help="Inspect or export saved conversations")
    session_actions = session_command.add_subparsers(dest="action", required=True)
    session_actions.add_parser("inspect").add_argument("path")
    session_find = session_actions.add_parser("find", help="Search saved sessions in one directory")
    session_find.add_argument("directory")
    session_find.add_argument("query")
    session_find.add_argument("--limit", type=int, default=20)
    export = session_actions.add_parser("export")
    export.add_argument("path")
    export.add_argument("--output", required=True)
    backup = commands.add_parser("backup", help="Create or restore a portable local backup")
    backup_actions = backup.add_subparsers(dest="action", required=True)
    backup_create = backup_actions.add_parser("create")
    backup_create.add_argument("--output", required=True)
    backup_create.add_argument("--session")
    backup_create.add_argument("--notes")
    backup_create.add_argument("--profile-file", help="Include the selected profile and its machine-specific paths")
    backup_inspect = backup_actions.add_parser("inspect")
    backup_inspect.add_argument("source")
    backup_restore = backup_actions.add_parser("restore")
    backup_restore.add_argument("source")
    backup_restore.add_argument("--directory", required=True, help="New destination directory")
    edit = commands.add_parser("edit", help="Review and apply a workspace text change")
    edit.add_argument("--root", required=True)
    edit.add_argument("--path", required=True, help="Relative destination within the workspace")
    edit.add_argument("--from-file", required=True, help="UTF-8 replacement text file")
    edit.add_argument("--dry-run", action="store_true")
    suggest_command = commands.add_parser("suggest", help="Ask a local model to propose a file replacement")
    suggest_command.add_argument("instruction")
    suggest_command.add_argument("--root", required=True)
    suggest_command.add_argument("--path", required=True)
    suggest_command.add_argument("--model", required=True)
    suggest_command.add_argument("--dry-run", action="store_true")
    batch = commands.add_parser("suggest-batch", help="Review model suggestions for up to five files")
    batch.add_argument("--root", required=True)
    batch.add_argument("--model", required=True)
    batch.add_argument("--paths", nargs="+", required=True)
    batch.add_argument("--dry-run", action="store_true")
    batch.add_argument("instruction")
    checkpoint = commands.add_parser("checkpoint", help="Create or review a local workspace backup")
    checkpoint_actions = checkpoint.add_subparsers(dest="action", required=True)
    create = checkpoint_actions.add_parser("create")
    create.add_argument("--root", required=True)
    create.add_argument("--output", required=True)
    create.add_argument("paths", nargs="+")
    restore = checkpoint_actions.add_parser("restore")
    restore.add_argument("--root", required=True)
    restore.add_argument("source")
    restore.add_argument("--dry-run", action="store_true")
    pending = checkpoint_actions.add_parser("pending")
    pending.add_argument("--root", required=True)
    pending.add_argument("--summary", action="store_true",
                         help="Count restorable, unchanged and manual files without showing contents")
    recover = checkpoint_actions.add_parser("recover")
    recover.add_argument("--root", required=True)
    recover.add_argument("source")
    recover.add_argument("--dry-run", action="store_true")
    for command in (batch, restore, recover):
        command.add_argument("--select", action="store_true", help="Choose file numbers after reviewing the diffs")
    memory = commands.add_parser("memory")
    memory.add_argument("--database", required=True, help="Local SQLite file")
    actions = memory.add_subparsers(dest="action", required=True)
    actions.add_parser("add").add_argument("content")
    listing = actions.add_parser("search")
    listing.add_argument("query", nargs="?", default="")
    listing.add_argument("--limit", type=int, default=20)
    retrieval = actions.add_parser("retrieve")
    retrieval.add_argument("query")
    retrieval.add_argument("--limit", type=int, default=5)
    actions.add_parser("remove").add_argument("id", type=int)
    promote = actions.add_parser("promote", help="Review a note as a durable Markdown rule")
    promote.add_argument("id", type=int)
    for key in ("root", "topic", "reason", "application"):
        promote.add_argument("--" + key, required=True)
    promote.add_argument("--rule", help="Override the note with a reviewed shorter rule")
    promote.add_argument("--dry-run", action="store_true")
    actions.add_parser("export").add_argument("path")
    note_import = actions.add_parser("import")
    note_import.add_argument("path")
    note_import.add_argument("--copy-conflicts", action="store_true", help="Copy conflicting notes to new IDs")
    args = parser.parse_args()
    if args.command == "handoff":
        try:
            print(handoff.preview(args.goal, args.kind, args.codex, args.antigravity,
                                  done=args.done, remaining=args.remaining, check=args.check,
                                  preferred=args.preferred, shareable=args.shareable, urgent=args.urgent))
        except ValueError as exc:
            parser.error(str(exc))
        return
    if args.command == "launch":
        profile = Path(args.profile).expanduser() if args.profile else default_profile()
        explicit = bool(args.profile)
        url = args.ollama_url
        args = parser.parse_args(["gui"])
        args.ollama_url = url
        args.profile = str(profile) if explicit or profile.is_file() else None
        args.language = "tr"
        args.stream = True
        if args.profile:
            args.language = None
            args.stream = False
    try:
        if args.command == "metrics":
            if args.action == "report":
                result = metrics.report(args.root, args.kind, args.agent)
            else:
                result = metrics.record(args.root, args.kind, args.agent, args.period, args.seconds,
                                        args.reexplanations, args.quota_interrupted == "yes",
                                        args.accepted == "yes", args.approve)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        if args.command == "handoff-save":
            from .handoff import save_checkpoint
            result = save_checkpoint(args.root, args.name, args.goal, args.kind, done=args.done,
                                     remaining=args.remaining, check=args.check, paths=args.path,
                                     approved=args.approve)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        if args.command == "handoff-resume":
            from .handoff import resume_checkpoint
            print(json.dumps(resume_checkpoint(args.root, args.name), ensure_ascii=False, indent=2))
            return
        if args.command == "checkpoint":
            workspace = Workspace(args.root)
            if args.action == "create":
                print("Created:", create_checkpoint(workspace, args.paths, args.output))
                return
            if args.action == "pending":
                print(json.dumps(pending_journals(workspace, summary=args.summary), indent=2))
                return
            if args.action == "recover":
                proposals, manual = review_journal(workspace, args.source)
                print("Manual review required:", json.dumps(manual, ensure_ascii=False))
                return _review_batch(workspace, proposals, args, "Restored:")
            return _review_batch(workspace, restore_proposals(workspace, args.source), args)
        if args.command == "backup":
            import zipfile
            from .backup import create_backup, restore_backup, inspect_backup
            try:
                if args.action == "create":
                    files = create_backup(args.output, session=args.session, notes=args.notes,
                                          profile=args.profile_file)
                elif args.action == "inspect":
                    files = inspect_backup(args.source)
                else:
                    files = restore_backup(args.source, args.directory)
            except (zipfile.BadZipFile, KeyError) as exc:
                raise ValueError("Invalid backup archive") from exc
            print(json.dumps(files, ensure_ascii=False))
            return
        if args.command == "session":
            from .session import load_session, export_markdown, find_sessions
            if args.action == "find":
                print(json.dumps(find_sessions(args.directory, args.query, args.limit), ensure_ascii=False, indent=2))
            elif args.action == "inspect":
                chat = load_session(args.path, None)
                print(json.dumps({"model": chat.model, "messages": len(chat.messages)}, indent=2))
            else:
                export_markdown(args.path, args.output)
                print("Exported:", args.output)
            return
        if args.command in ("chat", "gui"):
            apply_profile(args)
        if args.command == "memory":
            store = Memory(args.database)
            if args.action == "promote":
                from .clone import memory_proposal
                note = store.get(args.id)
                proposals = memory_proposal(args.root, args.topic, args.rule or note["content"],
                                            args.reason, args.application)
                if not args.dry_run and input("Apply displayed rule? Type APPLY: ").strip() == "APPLY":
                    if store.get(args.id) != note:
                        raise ValueError("Source note changed; review it again")
                    print("Applied:", json.dumps(apply_batch(Workspace(args.root), proposals, approved=True)))
            elif args.action == "add":
                print(store.add(args.content))
            elif args.action == "search":
                print(json.dumps(store.search(args.query, args.limit), ensure_ascii=False, indent=2))
            elif args.action == "retrieve":
                print(json.dumps(store.retrieve(args.query, args.limit), ensure_ascii=False, indent=2))
            elif args.action == "export":
                print("Exported notes:", store.export(args.path))
            elif args.action == "import":
                print("Imported notes:", store.import_file(args.path, copy_conflicts=args.copy_conflicts))
            else:
                print("Removed" if store.remove(args.id) else "Note not found")
            return
        if args.command == "mcp":
            from .mcp_server import serve
            serve(args.root)
            return
        if args.command == "symbols":
            from .symbols import lookup
            print(json.dumps(lookup(Workspace(args.root), args.symbol, args.limit)))
            return
        if args.command == "document-read":
            from .documents import read_document
            print(json.dumps(read_document(Workspace(args.root), args.path, args.query), ensure_ascii=True))
            return
        if args.command == "search":
            result = search_status(Workspace(args.root), args.query, args.limit, ranked=args.ranked)
            print(json.dumps(result if args.status else result["rows"], ensure_ascii=False, indent=2))
            return
        if args.command == "files":
            print(json.dumps(list_files(Workspace(args.root), args.limit), ensure_ascii=False, indent=2))
            return
        if args.command == "web":
            print(json.dumps(Searx(args.searx_url).search(args.query), ensure_ascii=False, indent=2))
            return
        if args.command == "edit":
            source = Path(args.from_file)
            with source.open("rb") as stream:
                replacement = stream.read(1024 * 1024 + 1)
            if len(replacement) > 1024 * 1024:
                raise ValueError("Replacement exceeds size limit")
            workspace = Workspace(args.root)
            proposal = workspace.propose(args.path, replacement.decode("utf-8"))
            if not proposal.diff:
                print("No changes")
                return
            print(display_diff(proposal.diff))
            if args.dry_run:
                return
            if input("Apply the displayed change? Type APPLY: ").strip() != "APPLY":
                print("Cancelled")
                return
            workspace.apply(proposal, approved=True)
            print("Applied:", proposal.relative)
            return
        options = {} if getattr(args, "think", None) is None else {"think": args.think}
        provider = Ollama(args.ollama_url, **options)
        if args.command == "smoke":
            from .smoke import live_smoke
            report = live_smoke(provider, args.model, args.embedding_model)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            if not report["ok"]:
                parser.exit(1)
            return
        if args.command == "configure":
            path = configure_profile(args.profile or default_profile(), args.model, provider.models(),
                                     language=args.language, notes=args.with_notes,
                                     session=args.save_session, overwrite=args.force)
            print("Profile saved:", path)
            return
        if args.command == "evaluate":
            if bool(args.index_db) != bool(args.model):
                raise ValueError("--index-db and --model must be supplied together")
            if args.compare and not args.index_db:
                raise ValueError("--compare requires --index-db and --model")
            workspace = Workspace(args.root)
            index = (SemanticIndex(workspace, args.index_db, provider, args.model, create=False)
                     if args.index_db else None)
            if args.compare:
                from .evaluate import compare
                print(json.dumps(compare(workspace, args.cases, index, args.limit), ensure_ascii=False, indent=2))
                return
            print(json.dumps(evaluate(workspace, args.cases, args.limit, index), ensure_ascii=False, indent=2))
            return
        if args.command == "hybrid":
            workspace = Workspace(args.root)
            index = SemanticIndex(workspace, args.database, provider, args.model, create=False)
            result = hybrid_status(workspace, index, args.query, args.limit)
            print(json.dumps(result if args.status else result["rows"], ensure_ascii=False, indent=2))
            return
        if args.command == "suggest-batch":
            workspace = Workspace(args.root)
            proposals = propose_batch(workspace, provider, args.model, args.paths, args.instruction)
            return _review_batch(workspace, proposals, args)
        if args.command == "suggest":
            workspace = Workspace(args.root)
            proposal = suggest(workspace, provider, args.model, args.path, args.instruction)
            if not proposal.diff:
                print("No changes")
                return
            print(display_diff(proposal.diff))
            if args.dry_run:
                return
            if input("Apply the displayed model change? Type APPLY: ").strip() != "APPLY":
                print("Cancelled")
                return
            workspace.apply(proposal, approved=True)
            print("Applied:", proposal.relative)
            return
        if args.command == "doctor":
            from .doctor import diagnose, private_preview
            report = diagnose(provider, args.root, args.index_db, args.model, args.embedding_model, args.desktop)
            print(json.dumps(private_preview(report) if args.share_preview else report, ensure_ascii=False, indent=2))
            if not report["ok"]:
                parser.exit(1)
            return
        if args.command == "index":
            if args.action == "rebuild":
                result = SemanticIndex.rebuild_to(Workspace(args.root), args.database, provider, args.model,
                    progress=lambda event: print(json.dumps(event, ensure_ascii=False), file=sys.stderr))
                print(json.dumps(result, ensure_ascii=False))
                return
            semantic_index = SemanticIndex(Workspace(args.root), args.database, provider, args.model,
                                           create=args.action == "build")
            if args.action == "build":
                print(json.dumps(semantic_index.build(progress=lambda event: print(
                    json.dumps(event, ensure_ascii=False), file=sys.stderr)), ensure_ascii=False))
            elif args.action == "status":
                print(json.dumps(semantic_index.status(), ensure_ascii=False, indent=2))
            else:
                if not args.text:
                    raise ValueError("Query requires --text")
                print(json.dumps(semantic_index.query(args.text), ensure_ascii=False, indent=2))
            return
        if args.command == "route":
            from dataclasses import asdict
            print(json.dumps(asdict(Router.load(args.config).select(args.message, provider.models())), ensure_ascii=False))
            return
        if args.command == "status":
            models = provider.models()
            if args.details:
                print(json.dumps({"models": [provider.model_info(model) for model in models[:100]],
                                  "truncated": len(models) > 100}, ensure_ascii=False, indent=2))
            else:
                print("Ollama models:", ", ".join(models) or "(none)")
        elif args.command == "ask":
            if not args.root and not args.memory_db and not args.searx_url:
                raise ValueError("Select --root, --memory-db or --searx-url")
            if args.index_db and (not args.root or not args.embedding_model):
                raise ValueError("--index-db requires --root and --embedding-model")
            workspace = Workspace(args.root) if args.root else None
            semantic_index = (SemanticIndex(workspace, args.index_db, provider, args.embedding_model, create=False)
                              if args.index_db else None)
            assistant = ResearchAssistant(
                provider, args.model,
                workspace,
                Memory(args.memory_db) if args.memory_db else None,
                semantic_index,
                Searx(args.searx_url) if args.searx_url else None,
            )
            evidence = []
            used = set()
            for round_number in range(1, args.rounds + 1):
                steps = [s for s in assistant.plan(args.question, prior=evidence)
                         if (s.tool, s.argument) not in used]
                if not steps and evidence:
                    break
                print("Proposed local reads, round", round_number)
                print(json.dumps([{"tool": s.tool, "argument": s.argument} for s in steps],
                                 ensure_ascii=False, indent=2))
                if input("Approve these reads? Type yes: ").strip().lower() != "yes":
                    print("Cancelled")
                    return
                answer, evidence = assistant.answer(args.question, steps, approved=True, prior=evidence)
                used.update((s.tool, s.argument) for s in steps)
                if sum(len(item["result"]) for item in evidence) >= 24000:
                    break
            print(answer)
            print(display_diff(evidence_summary(evidence)))
        elif args.command == "gui":
            from .gui import launch
            if args.auto_memory and not args.memory_db:
                raise ValueError("--auto-memory requires --memory-db")
            if bool(args.index_db) != bool(args.embedding_model):
                raise ValueError("--index-db and --embedding-model must be set together")
            launch(provider, args.model, args.memory_db, args.route_config,
                   args.index_db, args.embedding_model, args.auto_memory, args.searx_url,
                 args.session, args.stream, args.language or "en", profile_path=args.profile)
        else:
            if args.auto_memory and not args.memory_db:
                raise ValueError("--auto-memory requires --memory-db")
            models = provider.models()
            router = Router.load(args.route_config) if args.route_config else None
            from .session import SessionGuard
            session_guard = SessionGuard(args.session) if args.session else None
            chat = session_guard.load(provider) if session_guard and session_guard.fingerprint is not None else None
            if chat is not None:
                print("Resumed session with model:", chat.model)
            else:
                model = args.model or (router.models["general"] if router else None) or (models[0] if len(models) == 1 else None)
                if not model:
                    parser.exit(1, "Select a model using --model. Available: " + ", ".join(models) + "\n")
                chat = Chat(model, provider)
            print("Commands: /quit, /save PATH, /load PATH, /attach PATH, /files JSON_ARRAY, /find QUERY. File commands require --root.")
            attachment = None
            workspace = Workspace(args.root) if args.root else None
            notes = Memory(args.memory_db) if args.memory_db else None
            if notes:
                print("Memory commands: /remember TEXT, /recall QUERY, /context QUERY, /forget ID.")
            while True:
                try:
                    message = input("> ")
                except (EOFError, KeyboardInterrupt):
                    break
                if message == "/quit":
                    break
                try:
                    if message.startswith("/clone "):
                        if workspace is None:
                            print("Set --root first")
                            continue
                        from .clone import context_pack
                        selection = json.loads(message[7:])
                        if not isinstance(selection, dict) or set(selection) - {"topics", "skills"}:
                            raise ValueError("Provide topics and skills lists")
                        for key in ("topics", "skills"):
                            value = selection.get(key, [])
                            if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
                                raise ValueError("Invalid selection")
                        attachment = context_pack(workspace.root, selection.get("topics", []),
                                                  selection.get("skills", []))
                        print(json.dumps(attachment, ensure_ascii=False, indent=2))
                        print("Context attached to next message")
                    elif message.startswith(("/remember ", "/recall ", "/context ", "/forget ")):
                        if notes is None:
                            print("Set --memory-db first")
                            continue
                        command, value = message.split(" ", 1)
                        if command == "/remember":
                            print("Saved note", notes.add(value))
                        elif command == "/forget":
                            print("Removed" if notes.remove(int(value)) else "Note not found")
                        elif command == "/recall":
                            print(json.dumps(notes.search(value), ensure_ascii=False, indent=2))
                        else:
                            attachment = {"notes": compact_notes(notes.retrieve(value))}
                            print("Matching notes attached to next message")
                    elif message.startswith("/save "):
                        from .session import save_session
                        destination = message[6:].strip()
                        if session_guard and Path(destination).expanduser().resolve() == session_guard.path:
                            session_guard.save(chat)
                        else:
                            save_session(destination, chat)
                        print("Saved")
                    elif message.startswith("/load "):
                        from .session import load_session
                        source = message[6:].strip()
                        restored = load_session(source, provider)
                        if (session_guard and session_guard.fingerprint is not None
                                and Path(source).expanduser().resolve() != session_guard.path):
                            if input("Replace the autosaved chat on the next response? Type yes: ").strip().lower() != "yes":
                                print("Cancelled")
                                continue
                        chat = restored
                        attachment = None
                        print("Loaded")
                    elif message.startswith("/attach "):
                        if workspace is None:
                            print("Set --root first")
                            continue
                        name = message[8:].strip()
                        attachment = validate_context({"name": name, "content": workspace.read(name)})
                        print("Attached", name)
                    elif message.startswith("/files "):
                        if workspace is None:
                            print("Set --root first")
                            continue
                        attachment = file_context(workspace, json.loads(message[7:]))
                        print("Files attached")
                    elif message.startswith("/find "):
                        if workspace is None:
                            print("Set --root first")
                            continue
                        print(json.dumps(search(workspace, message[6:].strip()), ensure_ascii=False, indent=2))
                    elif message.strip():
                        if router:
                            selection = router.select(message, models)
                            chat.model = selection.model
                            print("Model:", selection.model, "Category:", selection.category)
                        context = (with_relevant_notes(notes, message, attachment)
                                   if args.auto_memory else attachment)
                        if args.stream:
                            try:
                                answer = chat.send(message, context, on_chunk=lambda part: print(part, end="", flush=True))
                            except KeyboardInterrupt:
                                print("\nResponse cancelled")
                                continue
                            print()
                        else:
                            try:
                                answer = chat.send(message, context)
                            except KeyboardInterrupt:
                                print("\nResponse cancelled")
                                continue
                        attachment = None
                        if not args.stream:
                            print(answer)
                        if args.session:
                            try:
                                session_guard.save(chat)
                            except (OSError, ValueError) as exc:
                                print("Session save failed:", exc)
                except (OSError, ValueError, RuntimeError) as exc:
                    print("Error:", exc)
    except (RuntimeError, ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, str(exc) + "\n")

if __name__ == "__main__":
    main()
