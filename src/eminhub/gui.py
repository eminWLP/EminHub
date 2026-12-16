"""Desktop interface for local chat and reviewed text changes."""
import threading
import queue
import sqlite3
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from .chat import Chat, validate_context
from .memory import Memory
from .routing import Router
from .assistant import ResearchAssistant, evidence_summary
from .semantic import SemanticIndex
from .suggest import suggest
from .context import compact_notes, with_relevant_notes, file_context
from .searx import Searx
import json
import tempfile
import zipfile
from .session import save_session, load_session, export_chat_markdown, SessionGuard
from .workspace import Workspace, display_diff


def flow_button(parent, **options):
    """Wrap toolbar buttons when the window becomes narrow."""
    if not hasattr(parent, "_flow_buttons"):
        parent._flow_buttons = []
        parent._flow_layout = None

        def layout(event=None):
            buttons = parent._flow_buttons
            if not buttons:
                return
            width = parent.winfo_width()
            cell = max(button.winfo_reqwidth() + 8 for button in buttons)
            columns = max(1, width // max(1, cell))
            signature = (columns, len(buttons))
            if signature == parent._flow_layout:
                return
            parent._flow_layout = signature
            for i, button in enumerate(buttons):
                button.grid_forget()
                button.grid(row=i // columns, column=i % columns, sticky="w", padx=4, pady=2)

        parent.bind("<Configure>", layout, add="+")
        parent._flow_relayout = layout
    button = ttk.Button(parent, **options)
    parent._flow_buttons.append(button)
    parent.after_idle(parent._flow_relayout)
    return button


def text_view(parent, *, readonly=False, width=80, height=24):
    container = ttk.Frame(parent)
    container.pack(fill="both", expand=True)
    view = tk.Text(container, wrap="none", width=width, height=height)
    vertical = ttk.Scrollbar(container, orient="vertical", command=view.yview)
    horizontal = ttk.Scrollbar(container, orient="horizontal", command=view.xview)
    view.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    vertical.pack(side="right", fill="y")
    horizontal.pack(side="bottom", fill="x")
    view.pack(side="left", fill="both", expand=True)
    if readonly:
        view.configure(state="disabled")
    return view


def set_view_text(view, content, *, readonly=False):
    view.configure(state="normal")
    view.delete("1.0", "end")
    view.insert("1.0", content)
    if readonly:
        view.configure(state="disabled")
from .locale import translator
from .batch import propose_batch, apply_batch
from .knowledge import list_files, ranked_search
from .profile import save_profile, default_profile
from .doctor import diagnose, format_report
from .checkpoint import create_checkpoint, restore_proposals

def launch(provider, initial_model=None, memory_db=None, route_config=None,
           index_db=None, embedding_model=None, auto_memory=False, searx_url=None,
           session=None, stream=False, language="en", profile_path=None):
    tr = translator(language)
    router = Router.load(route_config) if route_config else None
    session_guard = SessionGuard(session) if session else None
    restored = session_guard.load(provider) if session_guard else None
    notes = Memory(memory_db) if memory_db else None
    root = tk.Tk()
    root.title("EminHub" + (" · " + tr("Profile") + " · " + Path(profile_path).name if profile_path else ""))
    root.geometry("850x620")
    root.minsize(480, 360)
    menu = tk.Menu(root)
    backup_menu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label=tr("Backup"), menu=backup_menu)
    root.configure(menu=menu)
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)
    bar = ttk.Frame(frame)
    bar.pack(fill="x")
    tools = ttk.Frame(frame)
    tools.pack(fill="x", pady=(4, 0))
    ttk.Label(bar, text=tr("Model")).pack(side="left")
    model = tk.StringVar(value=initial_model or "")
    selector = ttk.Combobox(bar, textvariable=model, state="readonly", width=24)
    selector.pack(side="left", padx=8)
    status = tk.StringVar(value=tr("Loading models"))
    transcript = ttk.Frame(frame)
    transcript.pack(fill="both", expand=True, pady=10)
    log = tk.Text(transcript, state="disabled", wrap="word")
    scroll = ttk.Scrollbar(transcript, orient="vertical", command=log.yview)
    log.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    log.pack(side="left", fill="both", expand=True)
    entry = ttk.Entry(frame)
    entry.pack(fill="x")
    controls = ttk.Frame(frame)
    controls.pack(fill="x", pady=8)
    file_controls = ttk.Frame(frame)
    file_controls.pack(fill="x")
    state = {"chat": None, "busy": False, "attachment": None, "models": [], "dirty": False}

    pending = tk.StringVar()
    def set_attachment(value):
        state["attachment"] = value
        pending.set(tr("Pending attachment") + " · " + str(value.get("name") or
                    tr("Local notes" if "notes" in value else "Attach files")) if value else "")

    def detach():
        if not state["busy"]:
            set_attachment(None)

    ttk.Label(frame, textvariable=pending, wraplength=430).pack(anchor="w")
    flow_button(file_controls, text=tr("Remove attachment"), command=detach)

    def export_backup():
        if state["busy"] or not (state["chat"] or notes):
            return
        filename = filedialog.asksaveasfilename(defaultextension=".zip", filetypes=[("ZIP", "*.zip")], parent=root)
        if not filename:
            return
        try:
            from .backup import create_backup
            with tempfile.TemporaryDirectory() as folder:
                chat_path = None
                if state["chat"]:
                    chat_path = Path(folder) / "chat.json"
                    save_session(chat_path, state["chat"])
                create_backup(filename, session=chat_path, notes=memory_db if notes else None)
            messagebox.showinfo(tr("Backup"), tr("Backup created"), parent=root)
        except (OSError, ValueError, sqlite3.Error) as exc:
            messagebox.showerror(tr("Export failed"), str(exc), parent=root)

    def import_backup():
        if state["busy"]:
            return
        source = filedialog.askopenfilename(filetypes=[("ZIP", "*.zip")], parent=root)
        if not source:
            return
        parent = filedialog.askdirectory(title=tr("Select backup destination parent"), parent=root)
        if not parent:
            return
        name = simpledialog.askstring(tr("Backup"), tr("New folder name"), parent=root)
        if not name:
            return
        try:
            if Path(name).name != name or name in (".", "..") or ":" in name:
                raise ValueError("Enter a folder name without a path")
            from .backup import restore_backup, inspect_backup
            summary = inspect_backup(source)
            if not messagebox.askyesno(tr("Approve"),
                                       tr("Restore this backup?") + "\n" + json.dumps(summary, indent=2),
                                       parent=root):
                return
            restore_backup(source, Path(parent) / name)
            messagebox.showinfo(tr("Backup"), tr("Backup restored"), parent=root)
        except (OSError, ValueError, sqlite3.Error, zipfile.BadZipFile) as exc:
            messagebox.showerror(tr("Load failed"), str(exc), parent=root)

    backup_menu.add_command(label=tr("Create backup"), command=export_backup)
    backup_menu.add_command(label=tr("Restore backup"), command=import_backup)
    stop_stream = threading.Event()
    if restored:
        state["chat"] = restored
        model.set(restored.model)

    def append(text):
        log.configure(state="normal")
        log.insert("end", text + "\n\n")
        log.see("end")
        log.configure(state="disabled")

    if state["chat"]:
        for item in state["chat"].messages:
            append(item["role"] + ": " + item["content"])

    def background(work, done, on_event=None):
        results = queue.Queue()

        def run():
            try:
                value, error = (work(lambda event: results.put(("event", event, None)))
                                if on_event else work()), None
            except Exception as exc:
                value, error = None, str(exc)
            results.put(("done", value, error))

        def poll():
            for _ in range(100):
                try:
                    kind, value, error = results.get_nowait()
                except queue.Empty:
                    root.after(30, poll)
                    return
                if kind == "event":
                    on_event(value)
                else:
                    done(value, error)
                    return
            root.after(10, poll)

        threading.Thread(target=run, daemon=True).start()
        root.after(30, poll)

    def loaded(models, error):
        state["models"] = models or []
        status.set(error or tr("Ready" if models else "No local models found"))
        selector["values"] = models or []
        from .ollama import installed_model_name
        preferred = model.get() or initial_model
        selected = installed_model_name(preferred, models or [])
        if preferred and not selected:
            model.set("")
            if models:
                status.set(tr("Model unavailable") + " · " + preferred)
        else:
            model.set(selected or (models[0] if models else ""))

    def refresh_models():
        if state["busy"]:
            return
        status.set(tr("Loading models"))
        background(provider.models, loaded)

    ttk.Button(bar, text=tr("Refresh models"), command=refresh_models).pack(side="left")

    def model_details():
        if state["busy"] or not model.get():
            return
        selected = model.get()
        state["busy"] = True

        def finished(info, error):
            state["busy"] = False
            if error:
                messagebox.showerror(tr("Model details"), error, parent=root)
            else:
                messagebox.showinfo(tr("Model details"), json.dumps(info, ensure_ascii=False, indent=2), parent=root)
        background(lambda: provider.model_info(selected), finished)

    ttk.Button(bar, text=tr("Model details"), command=model_details).pack(side="left", padx=4)

    def send():
        msg = entry.get().strip()
        if state["busy"] or not msg or (not router and not model.get()):
            return
        selected = model.get()
        if router:
            try:
                selected = router.select(msg, state["models"]).model
            except ValueError as exc:
                messagebox.showerror(tr("Routing failed"), str(exc), parent=root)
                return
            model.set(selected)
        if state["chat"] is None:
            state["chat"] = Chat(selected, provider)
        chat = state["chat"]
        chat.model = selected
        original_attachment = state["attachment"]
        attachment = original_attachment
        if auto_memory:
            try:
                attachment = with_relevant_notes(notes, msg, attachment)
            except (OSError, ValueError, sqlite3.Error) as exc:
                messagebox.showerror(tr("Memory search failed"), str(exc), parent=root)
                return
        set_attachment(None)
        state["busy"] = True
        stop_stream.clear()
        if stream:
            stop_button.configure(state="normal")
        entry.delete(0, "end")
        append("You: " + msg)
        status.set(tr("Generating"))
        def work(emit=None):
            def receive(part):
                if stop_stream.is_set():
                    raise RuntimeError("Response stopped")
                emit(part)

            answer = (chat.send(msg, attachment, on_chunk=receive, cancel_event=stop_stream)
                      if emit else chat.send(msg, attachment))
            save_error = None
            if session:
                try:
                    session_guard.save(chat)
                except (OSError, ValueError) as exc:
                    save_error = str(exc)
            return answer, save_error

        def done(result, error):
            state["busy"] = False
            if not error:
                state["dirty"] = not session or bool(result[1])
            if stream:
                stop_button.configure(state="disabled")
            status.set(tr("Ready" if not error and not result[1] else
                       "Session save failed" if not error else "Request failed"))
            if error == "Response stopped":
                status.set(tr("Response stopped"))
            if error and state["attachment"] is None:
                set_attachment(original_attachment)
                if not entry.get():
                    entry.insert(0, msg)
            if stream:
                append(tr(error) if error == "Response stopped" else ("Error: " + error if error else ""))
            else:
                append("Error: " + error if error else "EminHub: " + result[0])
            if not error and result[1]:
                messagebox.showerror(tr("Session save failed"), result[1], parent=root)
        def show_chunk(part):
            log.configure(state="normal")
            log.insert("end", part)
            log.see("end")
            log.configure(state="disabled")

        if stream:
            append("EminHub:")
        background(work, done, show_chunk) if stream else background(work, done)

    def clear():
        if state["busy"]:
            return
        if not session and state["dirty"] and not messagebox.askyesno(
                tr("Approve"), tr("Discard this unsaved chat?"), parent=root):
            return
        if session and state["chat"] and state["chat"].messages:
            if not messagebox.askyesno(tr("Approve"), tr("Replace the saved session with an empty chat?"), parent=root):
                return
        empty = Chat(model.get() or state["chat"].model, provider) if session and (model.get() or state["chat"]) else None
        if session and empty:
            try:
                session_guard.save(empty)
            except (OSError, ValueError) as exc:
                messagebox.showerror(tr("Session save failed"), str(exc), parent=root)
                return
        state["chat"] = empty
        state["dirty"] = False
        set_attachment(None)
        status.set(tr("Ready"))
        log.configure(state="normal")
        log.delete("1.0", "end")
        log.configure(state="disabled")

    ttk.Button(controls, text=tr("Send"), command=send).pack(side="left")
    if stream:
        stop_button = ttk.Button(controls, text=tr("Stop"), state="disabled", command=stop_stream.set)
        stop_button.pack(side="left", padx=8)
    ttk.Button(controls, text=tr("New chat"), command=clear).pack(side="left", padx=8)

    def research():
        if state["busy"] or not model.get():
            return
        question = simpledialog.askstring(tr("Local research"), tr("Question"), parent=root)
        if not question:
            return
        include_files = messagebox.askyesno(
            tr("Research sources"), tr("Include files from a selected workspace?"), parent=root)
        if not include_files and not (notes or searx_url):
            messagebox.showinfo(tr("No sources"), tr("Configure notes or local web search, or select a workspace."), parent=root)
            return
        folder = filedialog.askdirectory(title=tr("Select workspace for local research")) if include_files else None
        if include_files and not folder:
            return
        try:
            workspace = Workspace(folder) if folder else None
            semantic = (SemanticIndex(workspace, index_db, provider, embedding_model, create=False)
                        if index_db and workspace else None)
        except (OSError, ValueError) as exc:
            messagebox.showerror(tr("Workspace failed"), str(exc), parent=root)
            return
        assistant = ResearchAssistant(provider, model.get(), workspace, notes, semantic,
                                      Searx(searx_url) if searx_url else None)
        state["busy"] = True
        status.set(tr("Preparing research plan"))

        def planned(steps, error):
            state["busy"] = False
            if error:
                status.set(tr("Research plan failed"))
                messagebox.showerror(tr("Research failed"), error, parent=root)
                return
            preview = tk.Toplevel(root)
            preview.title(tr("Review local reads"))
            display = tk.Text(preview, width=80, height=14, wrap="word")
            display.pack(fill="both", expand=True)
            display.insert("1.0", json.dumps(
                [{"tool": step.tool, "argument": step.argument} for step in steps],
                ensure_ascii=False, indent=2))
            display.configure(state="disabled")

            def approve():
                if state["busy"]:
                    return
                preview.destroy()
                state["busy"] = True
                status.set(tr("Reading approved sources"))

                def finished(result, failure):
                    state["busy"] = False
                    status.set(tr("Ready" if not failure else "Research failed"))
                    if failure:
                        messagebox.showerror(tr("Research failed"), failure, parent=root)
                    else:
                        answer, evidence = result
                        append("Research question: " + question)
                        append(evidence_summary(evidence, tr))
                        append("EminHub: " + answer)

                background(lambda: assistant.answer(question, steps, approved=True), finished)

            ttk.Button(preview, text=tr("Approve and answer"), command=approve).pack()
        background(lambda: assistant.plan(question), planned)

    flow_button(tools, text=tr("Local research"), command=research)

    def check_environment():
        if state["busy"]:
            return
        state["busy"] = True
        status.set(tr("Checking environment"))

        def finished(report, error):
            state["busy"] = False
            status.set(tr("Ready") if not error else tr("Request failed"))
            if error:
                messagebox.showerror(tr("Environment check"), error, parent=root)
            else:
                messagebox.showinfo(tr("Environment check"), format_report(report, tr), parent=root)

        background(lambda: diagnose(provider, index_database=index_db), finished)

    flow_button(tools, text=tr("Environment check"), command=check_environment)

    def check_model():
        if state["busy"] or not model.get():
            return
        if not messagebox.askyesno(tr("Model verification"), tr("Run local model checks?"), parent=root):
            return
        from .smoke import live_smoke
        selected = model.get()
        state["busy"] = True
        status.set(tr("Checking environment"))

        def finished(report, error):
            state["busy"] = False
            status.set(tr("Request failed") if error or not report["ok"] else tr("Ready"))
            if error:
                messagebox.showerror(tr("Model verification"), error, parent=root)
            else:
                lines = [tr(item["name"]) + " · " + (tr("Passed") if item["ok"] else item.get("error", tr("Request failed")))
                         for item in report["checks"]]
                messagebox.showinfo(tr("Model verification"), "\n".join(lines), parent=root)

        background(lambda: live_smoke(provider, selected), finished)

    flow_button(tools, text=tr("Model verification"), command=check_model)

    def build_index():
        if state["busy"] or not index_db or not embedding_model:
            return
        folder = filedialog.askdirectory(title=tr("Select workspace for semantic index"))
        if not folder:
            return
        if not messagebox.askyesno(
            tr("Build index"), tr("Send workspace text to the local embedding model and update the configured index?"),
            parent=root
        ):
            return
        try:
            index = SemanticIndex(Workspace(folder), index_db, provider, embedding_model)
        except (OSError, ValueError, sqlite3.Error) as exc:
            messagebox.showerror(tr("Index failed"), str(exc), parent=root)
            return
        state["busy"] = True
        status.set(tr("Building semantic index"))
        cancel = threading.Event()
        progress_window = tk.Toplevel(root)
        progress_window.title(tr("Build index"))
        progress_text = tk.StringVar(value=tr("Preparing index"))
        ttk.Label(progress_window, textvariable=progress_text).pack(padx=20, pady=12)
        ttk.Button(progress_window, text=tr("Stop"), command=cancel.set).pack(pady=8)
        progress_window.protocol("WM_DELETE_WINDOW", cancel.set)

        def progress(event):
            progress_text.set(event["status"] + ": " + event["path"])

        def finished(report, error):
            state["busy"] = False
            progress_window.destroy()
            status.set(tr("Index failed" if error else "Index stopped" if report.get("cancelled")
                          else "Index incomplete" if not report.get("complete") else "Index updated"))
            if error:
                messagebox.showerror(tr("Index failed"), error, parent=root)
            else:
                messagebox.showinfo(tr("Index report"), json.dumps(report, indent=2), parent=root)

        background(lambda emit: index.build(progress=emit, cancelled=cancel.is_set), finished, progress)

    if index_db and embedding_model:
        flow_button(tools, text=tr("Build index"), command=build_index)

        def index_status():
            if state["busy"]:
                return
            folder = filedialog.askdirectory(title=tr("Select indexed workspace"))
            if not folder:
                return
            try:
                index = SemanticIndex(Workspace(folder), index_db, provider, embedding_model, create=False)
            except (OSError, ValueError, sqlite3.Error) as exc:
                messagebox.showerror(tr("Index failed"), str(exc), parent=root)
                return
            state["busy"] = True
            status.set(tr("Checking index"))

            def finished(report, error):
                state["busy"] = False
                status.set(tr("Index check failed") if error else "Ready")
                if error:
                    messagebox.showerror(tr("Index failed"), error, parent=root)
                else:
                    messagebox.showinfo(tr("Index status"), json.dumps(report, indent=2), parent=root)

            background(index.status, finished)

        flow_button(tools, text=tr("Index status"), command=index_status)

    def save_note():
        content = simpledialog.askstring(tr("Save note"), tr("Note text"), parent=root)
        if content is None:
            return
        try:
            note_id = notes.add(content)
            status.set("Saved note " + str(note_id))
        except (ValueError, OSError, sqlite3.Error) as exc:
            messagebox.showerror("Save failed", str(exc), parent=root)

    def find_notes():
        if state["busy"]:
            return
        query = simpledialog.askstring(tr("Find notes"), tr("Search text"), parent=root)
        if query is None:
            return
        try:
            matches = notes.retrieve(query) if query.strip() else notes.search()
        except (ValueError, OSError, sqlite3.Error) as exc:
            messagebox.showerror("Search failed", str(exc), parent=root)
            return
        win = tk.Toplevel(root)
        win.title(tr("Local notes"))
        choices = tk.Listbox(win, height=6, exportselection=False)
        choices.pack(fill="x")
        display = tk.Text(win, width=70, height=18, wrap="word")
        display.pack(fill="both", expand=True)

        def redraw(event=None):
            selected = choices.curselection()
            content = matches[selected[0]]["content"] if selected else "No selection"
            display.configure(state="normal")
            display.delete("1.0", "end")
            display.insert("1.0", content)
            display.configure(state="disabled")

        def populate():
            choices.delete(0, "end")
            for note in matches:
                choices.insert("end", str(note["id"]) + ": " + note["content"][:70].replace("\n", " "))
            if matches:
                choices.selection_set(0)
            redraw()

        choices.bind("<<ListboxSelect>>", redraw)
        populate()

        def attach_notes():
            selected = choices.curselection()
            if state["busy"] or not selected:
                return
            if state["attachment"] is not None:
                if not messagebox.askyesno(tr("Replace attachment"), tr("Replace the pending attachment with these notes?"), parent=win):
                    return
            set_attachment({"notes": compact_notes([matches[selected[0]]])})
            status.set("Notes attached to next message")
            win.destroy()

        def delete_note():
            selected = choices.curselection()
            if not selected:
                return
            note = matches[selected[0]]
            if not messagebox.askyesno(tr("Approve"), tr("Delete selected note?"), parent=win):
                return
            try:
                notes.remove(note["id"])
            except (OSError, sqlite3.Error) as exc:
                messagebox.showerror(tr("Delete failed"), str(exc), parent=win)
                return
            matches.pop(selected[0])
            populate()

        def backup_notes():
            filename = filedialog.asksaveasfilename(defaultextension=".json", parent=win)
            if filename:
                try:
                    notes.export(filename)
                except (OSError, ValueError, sqlite3.Error) as exc:
                    messagebox.showerror("Export failed", str(exc), parent=win)

        def restore_notes():
            filename = filedialog.askopenfilename(parent=win, filetypes=[("JSON", "*.json")])
            if filename:
                try:
                    preview = notes.preview_import(filename)
                    if preview["conflicts"]:
                        messagebox.showerror(tr("Import failed"), "Note ID conflicts: " +
                                            str(preview["conflicts"][:20]), parent=win)
                        return
                    if not messagebox.askyesno(tr("Approve"), tr("Import notes from this backup?") +
                                               "\n" + json.dumps(preview), parent=win):
                        return
                    count = notes.import_file(filename)
                    matches[:] = notes.retrieve(query) if query.strip() else notes.search()
                    populate()
                    status.set("Imported notes: " + str(count))
                except (OSError, ValueError, sqlite3.Error) as exc:
                    messagebox.showerror(tr("Import failed"), str(exc), parent=win)

        actions = ttk.Frame(win)
        actions.pack(fill="x")
        ttk.Button(actions, text=tr("Attach note"), command=attach_notes).pack(side="left")
        ttk.Button(actions, text=tr("Delete note"), command=delete_note).pack(side="left")
        ttk.Button(actions, text=tr("Export notes"), command=backup_notes).pack(side="left")
        ttk.Button(actions, text=tr("Import notes"), command=restore_notes).pack(side="left")

    if notes:
        ttk.Button(controls, text=tr("Save note"), command=save_note).pack(side="left")
        ttk.Button(controls, text=tr("Find notes"), command=find_notes).pack(side="left", padx=8)
    def attach_file():
        from pathlib import Path
        if state["busy"]:
            return
        filename = filedialog.askopenfilename(title=tr("Attach text file"))
        if not filename:
            return
        path = Path(filename)
        try:
            content = Workspace(path.parent).read(path.name)
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror(tr("Attachment failed"), str(exc))
            return
        try:
            set_attachment(validate_context({"name": path.name, "content": content}))
        except ValueError as exc:
            messagebox.showerror("Attachment failed", str(exc), parent=root)
            return
        status.set("Attached: " + path.name)

    def attach_files():
        if state["busy"]:
            return
        folder = filedialog.askdirectory(title=tr("Select workspace for attachments"))
        if not folder:
            return
        names = filedialog.askopenfilenames(initialdir=folder, title=tr("Select up to 8 workspace files"))
        if not names:
            return
        try:
            workspace = Workspace(folder)
            paths = [str(Path(name).relative_to(workspace.root)) for name in names]
            attachment = file_context(workspace, paths)
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror(tr("Attachment failed"), str(exc), parent=root)
            return
        set_attachment(attachment)
        status.set("Attached " + str(len(paths)) + " files")

    def save_chat():
        if state["busy"] or state["chat"] is None:
            return
        filename = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if filename:
            try:
                if session_guard and Path(filename).resolve() == session_guard.path:
                    session_guard.save(state["chat"])
                else:
                    save_session(filename, state["chat"])
                state["dirty"] = False
            except (OSError, ValueError) as exc:
                messagebox.showerror("Save failed", str(exc))

    def load_chat(filename=None):
        if state["busy"]:
            return
        filename = filename or filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not filename:
            return
        try:
            restored = load_session(filename, provider)
            if state["dirty"] and not messagebox.askyesno(
                    tr("Approve"), tr("Discard this unsaved chat?"), parent=root):
                return
            if session:
                if not messagebox.askyesno(tr("Approve"), tr("Replace the autosaved session with this chat?"), parent=root):
                    return
                session_guard.save(restored)
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror("Load failed", str(exc))
            return
        set_attachment(None)
        state["chat"] = restored
        state["dirty"] = False
        model.set(restored.model)
        log.configure(state="normal")
        log.delete("1.0", "end")
        log.configure(state="disabled")
        for item in restored.messages:
            append(item["role"] + ": " + item["content"])

    def find_chats():
        if state["busy"]:
            return
        folder = filedialog.askdirectory(title=tr("Select session directory"), parent=root)
        if not folder:
            return
        query = simpledialog.askstring(tr("Find sessions"), tr("Search text"), parent=root)
        if not query:
            return
        from .session import find_sessions
        state["busy"] = True

        def finished(report, error):
            state["busy"] = False
            if error:
                messagebox.showerror(tr("Search failed"), error, parent=root)
                return
            win = tk.Toplevel(root)
            win.title(tr("Find sessions"))
            listing = tk.Listbox(win, width=90, height=12)
            listing.pack(fill="both", expand=True)
            for row in report["results"]:
                listing.insert("end", Path(row["path"]).name + "  ·  " + row["excerpt"].replace("\n", " "))
            if report["truncated"]:
                ttk.Label(win, text=tr("Search results are limited")).pack()

            def open_selected():
                selection = listing.curselection()
                if selection:
                    filename = report["results"][selection[0]]["path"]
                    win.destroy()
                    load_chat(filename)
            ttk.Button(win, text=tr("Open selected"), command=open_selected).pack()

        background(lambda: find_sessions(folder, query), finished)

    menu.add_command(label=tr("Find sessions"), command=find_chats)

    def export_chat():
        if state["busy"] or state["chat"] is None:
            return
        filename = filedialog.asksaveasfilename(defaultextension=".md", filetypes=[("Markdown", "*.md")], parent=root)
        if not filename:
            return
        try:
            export_chat_markdown(state["chat"], filename)
        except (OSError, ValueError) as exc:
            messagebox.showerror(tr("Export failed"), str(exc), parent=root)
        else:
            status.set("Exported: " + filename)

    flow_button(file_controls, text=tr("Workspace"), command=lambda: workspace_dialog(
        provider, model.get(), background, tr))
    flow_button(file_controls, text=tr("Attach file"), command=attach_file)
    flow_button(file_controls, text=tr("Attach files"), command=attach_files)
    flow_button(file_controls, text=tr("Save chat"), command=save_chat)
    flow_button(file_controls, text=tr("Load chat"), command=load_chat)
    ttk.Button(controls, text=tr("Export chat"), command=export_chat).pack(side="left", padx=8)

    def save_settings(use_default=False):
        if state["busy"]:
            return
        if use_default:
            destination = default_profile()
            if destination.exists() and not messagebox.askyesno(
                    tr("Approve"), tr("Replace the default startup profile?"), parent=root):
                return
            filename = str(destination)
        else:
            filename = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")], parent=root)
        if not filename:
            return
        settings = {"language": language, "stream": stream, "auto_memory": auto_memory}
        for key, value in (("model", model.get()), ("memory_db", memory_db), ("route_config", route_config),
                           ("index_db", index_db), ("embedding_model", embedding_model),
                           ("searx_url", searx_url), ("session", session)):
            if value:
                settings[key] = (str(Path(value).expanduser().resolve())
                                 if key in ("memory_db", "route_config", "index_db", "session") else str(value))
        try:
            if use_default:
                destination.parent.mkdir(parents=True, exist_ok=True)
            save_profile(filename, settings)
        except (OSError, ValueError) as exc:
            messagebox.showerror(tr("Save failed"), str(exc), parent=root)
        else:
            status.set("Profile saved: " + filename)

    flow_button(file_controls, text=tr("Save profile"), command=save_settings)
    flow_button(file_controls, text=tr("Set startup profile"), command=lambda: save_settings(True))
    ttk.Label(frame, textvariable=status).pack(anchor="w")
    entry.bind("<Return>", lambda event: send())
    root.bind("<Control-s>", lambda event: save_chat())
    root.bind("<Control-o>", lambda event: load_chat())
    root.bind("<Control-n>", lambda event: clear())
    root.bind("<Control-l>", lambda event: entry.focus_set())
    if stream:
        root.bind("<Escape>", lambda event: stop_stream.set())

    def close():
        if state["busy"]:
            if not messagebox.askyesno(tr("Approve"), tr("Close while a request is running?"), parent=root):
                return
            stop_stream.set()
        if state["dirty"] and not messagebox.askyesno(tr("Approve"), tr("Discard this unsaved chat?"), parent=root):
            return
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    refresh_models()
    root.mainloop()

def workspace_dialog(provider=None, model=None, background=None, tr=lambda text: text):
    folder = filedialog.askdirectory(title=tr("Select workspace"))
    if not folder:
        return
    try:
        workspace = Workspace(folder)
    except (OSError, ValueError) as exc:
        messagebox.showerror("Workspace failed", str(exc))
        return
    win = tk.Toplevel()
    win.title(tr("Review workspace change"))
    win.geometry("760x540")
    ttk.Label(win, text=tr("Relative file path")).pack(anchor="w")
    path = ttk.Entry(win)
    path.pack(fill="x")
    editor = text_view(win)
    baseline = {"content": "", "path": None}
    controls = ttk.Frame(win)
    controls.pack(fill="x")

    def close_workspace():
        if (editor.get("1.0", "end-1c") != baseline["content"] and
                not messagebox.askyesno(tr("Approve"), tr("Discard unsaved editor changes?"), parent=win)):
            return
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", close_workspace)

    def load(relative=None, line=None):
        if (editor.get("1.0", "end-1c") != baseline["content"] and
                not messagebox.askyesno(tr("Approve"), tr("Discard unsaved editor changes?"), parent=win)):
            return
        try:
            selected = relative or path.get()
            data = workspace.read(selected)
            path.delete(0, "end")
            path.insert(0, selected)
            set_view_text(editor, data)
            baseline["content"] = data
            baseline["path"] = selected
            if line:
                editor.mark_set("insert", str(line) + ".0")
                editor.see("insert")
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror(tr("Read failed"), str(exc), parent=win)

    def browse():
        browser = tk.Toplevel(win)
        browser.title(tr("Browse files"))
        query = ttk.Entry(browser)
        query.pack(fill="x")
        results = tk.Listbox(browser, width=85, height=20, exportselection=False)
        results.pack(fill="both", expand=True)
        rows = []
        generation = 0

        def show(found, error, request):
            if not browser.winfo_exists() or request != generation:
                return
            if error:
                messagebox.showerror(tr("Read failed"), error, parent=browser)
                return
            rows[:] = found
            results.delete(0, "end")
            for row in rows:
                suffix = "  (" + str(row["line"]) + ")" if "line" in row else ""
                results.insert("end", row["path"] + suffix)

        def search_files():
            nonlocal generation
            generation += 1
            request = generation
            value = query.get().strip()
            work = (lambda: ranked_search(workspace, value, 20)) if value else (lambda: list_files(workspace))
            if background:
                background(work, lambda found, error: show(found, error, request))
            else:
                try:
                    show(work(), None, request)
                except (OSError, ValueError) as exc:
                    show(None, str(exc), request)

        def select_file(event=None):
            selection = results.curselection()
            if not selection:
                return
            row = rows[selection[0]]
            browser.destroy()
            load(row["path"], row.get("line"))

        ttk.Button(browser, text=tr("Search files"), command=search_files).pack(side="left")
        ttk.Button(browser, text=tr("Open selected"), command=select_file).pack(side="left")
        query.bind("<Return>", lambda event: search_files())
        results.bind("<Double-Button-1>", select_file)
        search_files()
    def show_preview(proposal):
        if not proposal.diff:
            messagebox.showinfo(tr("Review"), tr("No text changes"), parent=win)
            return
        preview = tk.Toplevel(win)
        preview.title("Review " + proposal.relative)
        preview.geometry("760x480")
        display = text_view(preview, readonly=True)
        set_view_text(display, display_diff(proposal.diff), readonly=True)
        def apply():
            if not messagebox.askyesno(tr("Approve"), tr("Apply this displayed change?"), parent=preview):
                return
            try:
                workspace.apply(proposal, approved=True)
                if path.get() == proposal.relative and editor.get("1.0", "end-1c") == proposal.replacement:
                    baseline["content"] = proposal.replacement
                    baseline["path"] = proposal.relative
                preview.destroy()
                messagebox.showinfo(tr("Applied"), tr("File updated"), parent=win)
            except (OSError, ValueError) as exc:
                messagebox.showerror("Apply failed", str(exc), parent=preview)
        ttk.Button(preview, text=tr("Approve and apply"), command=apply).pack()
    def review():
        try:
            relative = path.get()
            replacement = editor.get("1.0", "end-1c")
            if baseline["path"] is not None:
                if workspace.path(relative) != workspace.path(baseline["path"]):
                    raise ValueError("Load the selected file before editing")
                proposal = workspace.propose_from_snapshot(relative, replacement, baseline["content"])
            else:
                if workspace.read_bytes(relative) is not None:
                    raise ValueError("Load the selected file before editing")
                proposal = workspace.propose(relative, replacement)
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror("Proposal failed", str(exc), parent=win)
            return
        show_preview(proposal)

    def model_suggestion():
        if not provider or not model or not background:
            messagebox.showerror(tr("Model unavailable"), tr("Select a local model first"), parent=win)
            return
        relative = path.get().strip()
        instruction = simpledialog.askstring("Suggest change", tr("Describe the change"), parent=win)
        if not instruction:
            return
        try:
            workspace.path(relative)
        except (OSError, ValueError) as exc:
            messagebox.showerror(tr("Invalid path"), str(exc), parent=win)
            return
        pending = tk.Toplevel(win)
        pending.title(tr("Generating suggestion"))
        ttk.Label(pending, text=tr("Waiting for local model...")).pack(padx=24, pady=20)

        def finished(proposal, error):
            if pending.winfo_exists():
                pending.destroy()
            if not win.winfo_exists():
                return
            if error:
                messagebox.showerror(tr("Suggestion failed"), error, parent=win)
            else:
                show_preview(proposal)

        background(lambda: suggest(workspace, provider, model, relative, instruction), finished)

    def batch_suggestion():
        if not provider or not model or not background:
            messagebox.showerror(tr("Model unavailable"), tr("Select a local model first"), parent=win)
            return
        raw = simpledialog.askstring(tr("Batch suggestion"), tr('Relative paths as JSON, for example ["a.txt","b.txt"]'), parent=win)
        if not raw:
            return
        try:
            paths = json.loads(raw)
            if not isinstance(paths, list) or any(not isinstance(p, str) for p in paths):
                raise ValueError("Expected a list of paths")
        except ValueError as exc:
            messagebox.showerror(tr("Invalid paths"), str(exc), parent=win)
            return
        instruction = simpledialog.askstring(tr("Batch suggestion"), tr("Describe the change"), parent=win)
        if not instruction:
            return
        pending = tk.Toplevel(win)
        pending.title(tr("Generating suggestions"))
        ttk.Label(pending, text=tr("Waiting for local model...")).pack(padx=24, pady=20)

        def finished(proposals, error):
            if pending.winfo_exists():
                pending.destroy()
            if not win.winfo_exists():
                return
            if error:
                messagebox.showerror(tr("Suggestion failed"), error, parent=win)
                return
            preview = tk.Toplevel(win)
            preview.title(tr("Review batch"))
            display = text_view(preview, readonly=True, width=90, height=25)
            set_view_text(display, display_diff("\n".join(p.diff or ("No changes: " + p.relative) for p in proposals)),
                          readonly=True)

            def apply():
                if not messagebox.askyesno(tr("Approve"), tr("Apply all displayed changes? A write failure can leave earlier files changed."), parent=preview):
                    return
                try:
                    applied = apply_batch(workspace, proposals, approved=True)
                except (OSError, ValueError, RuntimeError) as exc:
                    messagebox.showerror("Apply failed", str(exc), parent=preview)
                    return
                preview.destroy()
                messagebox.showinfo("Applied", "\n".join(applied) or tr("No changes"), parent=win)

            ttk.Button(preview, text=tr("Approve and apply"), command=apply).pack()

        background(lambda: propose_batch(workspace, provider, model, paths, instruction), finished)

    ttk.Button(controls, text=tr("Load existing"), command=load).pack(side="left")
    ttk.Button(controls, text=tr("Browse files"), command=browse).pack(side="left", padx=8)
    ttk.Button(controls, text=tr("Review change"), command=review).pack(side="left", padx=8)
    ttk.Button(controls, text=tr("Ask model"), command=model_suggestion).pack(side="left")
    ttk.Button(controls, text=tr("Batch suggestion"), command=batch_suggestion).pack(side="left")

    def backup_file():
        relative = path.get().strip()
        if not relative:
            messagebox.showerror(tr("Read failed"), tr("Select a file first"), parent=win)
            return
        destination = filedialog.asksaveasfilename(defaultextension=".json", parent=win)
        if not destination:
            return
        try:
            create_checkpoint(workspace, [relative], destination)
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror(tr("Export failed"), str(exc), parent=win)
        else:
            messagebox.showinfo(tr("Applied"), tr("Backup created"), parent=win)

    def restore_backup():
        source = filedialog.askopenfilename(filetypes=[("JSON", "*.json")], parent=win)
        if not source:
            return
        try:
            proposals = restore_proposals(workspace, source)
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror(tr("Read failed"), str(exc), parent=win)
            return
        preview = tk.Toplevel(win)
        preview.title(tr("Review"))
        display = text_view(preview, readonly=True)
        set_view_text(display, display_diff("\n".join(p.diff or p.relative for p in proposals)), readonly=True)

        def apply():
            if not messagebox.askyesno(tr("Approve"), tr("Apply all displayed changes? A write failure can leave earlier files changed."), parent=preview):
                return
            try:
                apply_batch(workspace, proposals, approved=True)
            except (OSError, ValueError, RuntimeError) as exc:
                messagebox.showerror(tr("Apply failed"), str(exc), parent=preview)
                return
            preview.destroy()
            messagebox.showinfo(tr("Applied"), tr("File updated"), parent=win)

        ttk.Button(preview, text=tr("Approve"), command=apply).pack()

    backup_controls = ttk.Frame(win)
    backup_controls.pack(fill="x")
    ttk.Button(backup_controls, text=tr("Backup file"), command=backup_file).pack(side="left")
    ttk.Button(backup_controls, text=tr("Restore backup"), command=restore_backup).pack(side="left")
