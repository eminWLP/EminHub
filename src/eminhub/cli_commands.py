"""Command handlers for the EminHub CLI."""
import json
from pathlib import Path
import sys
from .assistant import ResearchAssistant, evidence_summary
from .batch import apply_batch, select_changes
from .chat import Chat, validate_context
from .checkpoint import create_checkpoint, pending_journals, restore_proposals, review_journal
from .context import compact_notes, file_context, with_relevant_notes
from .evaluate import evaluate
from .hybrid import hybrid_status
from .knowledge import list_files, search, search_status
from .memory import Memory
from .profile import apply_profile, configure_profile
from .routing import Router
from .searx import Searx
from .semantic import SemanticIndex
from .suggest import suggest
from .workspace import Workspace, display_diff


def _print_json(value, *, ensure_ascii=False, indent=2):
    print(json.dumps(value, ensure_ascii=ensure_ascii, indent=indent))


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


def _handle_memory(args):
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
        _print_json(store.search(args.query, args.limit))
    elif args.action == "retrieve":
        _print_json(store.retrieve(args.query, args.limit))
    elif args.action == "export":
        print("Exported notes:", store.export(args.path))
    elif args.action == "import":
        print("Imported notes:", store.import_file(args.path, copy_conflicts=args.copy_conflicts))
    else:
        print("Removed" if store.remove(args.id) else "Note not found")


def _handle_edit(args):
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


def _run_local_command(args):
    from . import metrics

    cmd = args.command
    if cmd == "rollout":
        from .runtime.rollout import Rollout
        log = Rollout(args.sessions)
        if args.action == "list":
            _print_json(log.threads())
        elif args.action == "inspect":
            _print_json(log.resume(args.thread))
        else:
            _print_json({"threadId": log.fork(args.thread, args.turn)})
    elif cmd == "metrics":
        result = (metrics.report(args.root, args.kind, args.agent) if args.action == "report"
                  else metrics.record(args.root, args.kind, args.agent, args.period, args.seconds,
                                      args.reexplanations, args.quota_interrupted == "yes",
                                      args.accepted == "yes", args.approve))
        _print_json(result)
    elif cmd == "handoff-save":
        from .handoff import save_checkpoint
        _print_json(save_checkpoint(args.root, args.name, args.goal, args.kind, done=args.done,
                                    remaining=args.remaining, check=args.check, paths=args.path,
                                    approved=args.approve))
    elif cmd == "handoff-resume":
        from .handoff import resume_checkpoint
        _print_json(resume_checkpoint(args.root, args.name))
    elif cmd == "checkpoint":
        workspace = Workspace(args.root)
        if args.action == "create":
            print("Created:", create_checkpoint(workspace, args.paths, args.output))
        elif args.action == "pending":
            print(json.dumps(pending_journals(workspace, summary=args.summary), indent=2))
        elif args.action == "recover":
            proposals, manual = review_journal(workspace, args.source)
            print("Manual review required:", json.dumps(manual, ensure_ascii=False))
            _review_batch(workspace, proposals, args, "Restored:")
        else:
            _review_batch(workspace, restore_proposals(workspace, args.source), args)
    elif cmd == "backup":
        import zipfile
        from .backup import create_backup, inspect_backup, restore_backup
        try:
            if args.action == "create":
                files = create_backup(args.output, session=args.session, notes=args.notes, profile=args.profile_file)
            elif args.action == "inspect":
                files = inspect_backup(args.source)
            else:
                files = restore_backup(args.source, args.directory)
        except (zipfile.BadZipFile, KeyError) as exc:
            raise ValueError("Invalid backup archive") from exc
        print(json.dumps(files, ensure_ascii=False))
    elif cmd == "session":
        from .session import export_markdown, find_sessions, load_session
        if args.action == "find":
            _print_json(find_sessions(args.directory, args.query, args.limit))
        elif args.action == "inspect":
            chat = load_session(args.path, None)
            print(json.dumps({"model": chat.model, "messages": len(chat.messages)}, indent=2))
        else:
            export_markdown(args.path, args.output)
            print("Exported:", args.output)
    elif cmd == "memory":
        _handle_memory(args)
    elif cmd == "mcp":
        from .mcp_server import serve
        serve(args.root)
    elif cmd == "symbols":
        from .symbols import lookup
        print(json.dumps(lookup(Workspace(args.root), args.symbol, args.limit)))
    elif cmd == "document-read":
        from .documents import read_document
        print(json.dumps(read_document(Workspace(args.root), args.path, args.query), ensure_ascii=True))
    elif cmd == "search":
        result = search_status(Workspace(args.root), args.query, args.limit, ranked=args.ranked)
        _print_json(result if args.status else result["rows"])
    elif cmd == "files":
        _print_json(list_files(Workspace(args.root), args.limit))
    elif cmd == "web":
        _print_json(Searx(args.searx_url).search(args.query))
    elif cmd == "edit":
        _handle_edit(args)
    else:
        return False
    return True


def _run_index(args, provider):
    emit = lambda event: print(json.dumps(event, ensure_ascii=False), file=sys.stderr)
    if args.action == "rebuild":
        print(json.dumps(SemanticIndex.rebuild_to(Workspace(args.root), args.database, provider, args.model,
                                                  progress=emit), ensure_ascii=False))
        return
    semantic_index = SemanticIndex(Workspace(args.root), args.database, provider, args.model,
                                   create=args.action == "build")
    if args.action == "build":
        print(json.dumps(semantic_index.build(progress=emit), ensure_ascii=False))
    elif args.action == "status":
        _print_json(semantic_index.status())
    else:
        if not args.text:
            raise ValueError("Query requires --text")
        _print_json(semantic_index.query(args.text))


def _run_ask(args, provider):
    if not args.root and not args.memory_db and not args.searx_url:
        raise ValueError("Select --root, --memory-db or --searx-url")
    if args.index_db and (not args.root or not args.embedding_model):
        raise ValueError("--index-db requires --root and --embedding-model")
    workspace = Workspace(args.root) if args.root else None
    semantic_index = (SemanticIndex(workspace, args.index_db, provider, args.embedding_model, create=False)
                      if args.index_db else None)
    assistant = ResearchAssistant(
        provider, args.model, workspace,
        Memory(args.memory_db) if args.memory_db else None,
        semantic_index,
        Searx(args.searx_url) if args.searx_url else None,
    )
    evidence, used = [], set()
    for round_number in range(1, args.rounds + 1):
        steps = [s for s in assistant.plan(args.question, prior=evidence) if (s.tool, s.argument) not in used]
        if not steps and evidence:
            break
        print("Proposed local reads, round", round_number)
        _print_json([{"tool": s.tool, "argument": s.argument} for s in steps])
        if input("Approve these reads? Type yes: ").strip().lower() != "yes":
            print("Cancelled")
            return
        answer, evidence = assistant.answer(args.question, steps, approved=True, prior=evidence)
        used.update((s.tool, s.argument) for s in steps)
        if sum(len(item["result"]) for item in evidence) >= 24000:
            break
    print(answer)
    print(display_diff(evidence_summary(evidence)))


def _run_ollama_command(args, parser, provider, *, default_profile_fn, propose_batch_fn):
    cmd = args.command
    if cmd == "smoke":
        from .smoke import live_smoke
        report = live_smoke(provider, args.model, args.embedding_model)
        _print_json(report)
        if not report["ok"]:
            parser.exit(1)
    elif cmd == "configure":
        path = configure_profile(args.profile or default_profile_fn(), args.model, provider.models(),
                                 language=args.language, notes=args.with_notes,
                                 session=args.save_session, overwrite=args.force)
        print("Profile saved:", path)
    elif cmd == "evaluate":
        if bool(args.index_db) != bool(args.model):
            raise ValueError("--index-db and --model must be supplied together")
        if args.compare and not args.index_db:
            raise ValueError("--compare requires --index-db and --model")
        workspace = Workspace(args.root)
        index = (SemanticIndex(workspace, args.index_db, provider, args.model, create=False)
                 if args.index_db else None)
        if args.compare:
            from .evaluate import compare
            _print_json(compare(workspace, args.cases, index, args.limit))
        else:
            _print_json(evaluate(workspace, args.cases, args.limit, index))
    elif cmd == "hybrid":
        workspace = Workspace(args.root)
        index = SemanticIndex(workspace, args.database, provider, args.model, create=False)
        result = hybrid_status(workspace, index, args.query, args.limit)
        _print_json(result if args.status else result["rows"])
    elif cmd == "suggest-batch":
        workspace = Workspace(args.root)
        _review_batch(workspace, propose_batch_fn(workspace, provider, args.model, args.paths, args.instruction), args)
    elif cmd == "suggest":
        workspace = Workspace(args.root)
        proposal = suggest(workspace, provider, args.model, args.path, args.instruction)
        if not proposal.diff:
            print("No changes")
            return True
        print(display_diff(proposal.diff))
        if not args.dry_run:
            if input("Apply the displayed model change? Type APPLY: ").strip() != "APPLY":
                print("Cancelled")
                return True
            workspace.apply(proposal, approved=True)
            print("Applied:", proposal.relative)
    elif cmd == "doctor":
        from .doctor import diagnose, private_preview
        report = diagnose(provider, args.root, args.index_db, args.model, args.embedding_model, args.desktop)
        _print_json(private_preview(report) if args.share_preview else report)
        if not report["ok"]:
            parser.exit(1)
    elif cmd == "index":
        _run_index(args, provider)
    elif cmd == "route":
        from dataclasses import asdict
        print(json.dumps(asdict(Router.load(args.config).select(args.message, provider.models())), ensure_ascii=False))
    elif cmd == "status":
        models = provider.models()
        if args.details:
            _print_json({"models": [provider.model_info(model) for model in models[:100]],
                         "truncated": len(models) > 100})
        else:
            print("Ollama models:", ", ".join(models) or "(none)")
    elif cmd == "ask":
        _run_ask(args, provider)
    elif cmd == "gui":
        from .gui import launch
        if args.auto_memory and not args.memory_db:
            raise ValueError("--auto-memory requires --memory-db")
        if bool(args.index_db) != bool(args.embedding_model):
            raise ValueError("--index-db and --embedding-model must be set together")
        launch(provider, args.model, args.memory_db, args.route_config,
               args.index_db, args.embedding_model, args.auto_memory, args.searx_url,
               args.session, args.stream, args.language or "en", profile_path=args.profile)
    else:
        return False
    return True


def _handle_slash(message, state):
    workspace, notes, session_guard, provider = (
        state["workspace"], state["notes"], state["session_guard"], state["provider"])
    if message.startswith("/clone "):
        if workspace is None:
            print("Set --root first")
            return
        from .clone import context_pack
        selection = json.loads(message[7:])
        if not isinstance(selection, dict) or set(selection) - {"topics", "skills"}:
            raise ValueError("Provide topics and skills lists")
        for key in ("topics", "skills"):
            value = selection.get(key, [])
            if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
                raise ValueError("Invalid selection")
        state["attachment"] = context_pack(workspace.root, selection.get("topics", []),
                                           selection.get("skills", []))
        _print_json(state["attachment"])
        print("Context attached to next message")
    elif message.startswith(("/remember ", "/recall ", "/context ", "/forget ")):
        if notes is None:
            print("Set --memory-db first")
            return
        command, value = message.split(" ", 1)
        if command == "/remember":
            print("Saved note", notes.add(value))
        elif command == "/forget":
            print("Removed" if notes.remove(int(value)) else "Note not found")
        elif command == "/recall":
            _print_json(notes.search(value))
        else:
            state["attachment"] = {"notes": compact_notes(notes.retrieve(value))}
            print("Matching notes attached to next message")
    elif message.startswith("/save "):
        from .session import save_session
        destination = message[6:].strip()
        if session_guard and Path(destination).expanduser().resolve() == session_guard.path:
            session_guard.save(state["chat"])
        else:
            save_session(destination, state["chat"])
        print("Saved")
    elif message.startswith("/load "):
        from .session import load_session
        source = message[6:].strip()
        restored = load_session(source, provider)
        if (session_guard and session_guard.fingerprint is not None
                and Path(source).expanduser().resolve() != session_guard.path):
            if input("Replace the autosaved chat on the next response? Type yes: ").strip().lower() != "yes":
                print("Cancelled")
                return
        state["chat"], state["attachment"] = restored, None
        print("Loaded")
    elif message.startswith("/attach "):
        if workspace is None:
            print("Set --root first")
            return
        name = message[8:].strip()
        state["attachment"] = validate_context({"name": name, "content": workspace.read(name)})
        print("Attached", name)
    elif message.startswith("/files "):
        if workspace is None:
            print("Set --root first")
            return
        state["attachment"] = file_context(workspace, json.loads(message[7:]))
        print("Files attached")
    elif message.startswith("/find "):
        if workspace is None:
            print("Set --root first")
            return
        _print_json(search(workspace, message[6:].strip()))


def _run_chat_repl(args, parser, provider):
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
    notes = Memory(args.memory_db) if args.memory_db else None
    if notes:
        print("Memory commands: /remember TEXT, /recall QUERY, /context QUERY, /forget ID.")
    state = {"chat": chat, "attachment": None, "workspace": Workspace(args.root) if args.root else None,
             "notes": notes, "session_guard": session_guard, "provider": provider}
    while True:
        try:
            message = input("> ")
        except (EOFError, KeyboardInterrupt):
            break
        if message == "/quit":
            break
        try:
            if message.startswith(("/clone ", "/remember ", "/recall ", "/context ", "/forget ",
                                   "/save ", "/load ", "/attach ", "/files ", "/find ")):
                _handle_slash(message, state)
            elif message.strip():
                if router:
                    selection = router.select(message, models)
                    state["chat"].model = selection.model
                    print("Model:", selection.model, "Category:", selection.category)
                context = (with_relevant_notes(notes, message, state["attachment"])
                           if args.auto_memory else state["attachment"])
                try:
                    kwargs = {"on_chunk": lambda part: print(part, end="", flush=True)} if args.stream else {}
                    answer = state["chat"].send(message, context, **kwargs)
                except KeyboardInterrupt:
                    print("\nResponse cancelled")
                    continue
                state["attachment"] = None
                print() if args.stream else print(answer)
                if args.session:
                    try:
                        session_guard.save(state["chat"])
                    except (OSError, ValueError) as exc:
                        print("Session save failed:", exc)
        except (OSError, ValueError, RuntimeError) as exc:
            print("Error:", exc)


def dispatch(args, parser, *, ollama_cls, default_profile_fn, propose_batch_fn):
    if _run_local_command(args):
        return
    options = {} if getattr(args, "think", None) is None else {"think": args.think}
    provider = ollama_cls(args.ollama_url, **options)
    if _run_ollama_command(args, parser, provider,
                           default_profile_fn=default_profile_fn, propose_batch_fn=propose_batch_fn):
        return
    _run_chat_repl(args, parser, provider)
