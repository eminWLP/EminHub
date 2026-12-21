"""Desktop interface for local chat and reviewed text changes."""
import json
from pathlib import Path
import queue
import sqlite3
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from .chat import Chat, validate_context
from .context import file_context, with_relevant_notes
from . import gui_panels as panels
from .locale import translator
from .memory import Memory
from .routing import Router
from .session import SessionGuard, export_chat_markdown, load_session, save_session
from .workspace import Workspace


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

    state = {"chat": None, "busy": False, "attachment": None, "models": [], "dirty": False, "drafts": []}
    model = tk.StringVar(value=initial_model or "")
    status = tk.StringVar(value=tr("Loading models"))
    pending = tk.StringVar()
    stop_stream = threading.Event()

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)
    bar = ttk.Frame(frame)
    bar.pack(fill="x")
    tools = ttk.Frame(frame)
    tools.pack(fill="x", pady=(4, 0))
    ttk.Label(bar, text=tr("Model")).pack(side="left")
    selector = ttk.Combobox(bar, textvariable=model, state="readonly", width=24)
    selector.pack(side="left", padx=8)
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
    ttk.Label(frame, textvariable=pending, wraplength=430).pack(anchor="w")

    def set_attachment(value):
        state["attachment"] = value
        pending.set(tr("Pending attachment") + " · " + str(value.get("name") or
                    tr("Local notes" if "notes" in value else "Attach files")) if value else "")

    def append(text):
        log.configure(state="normal")
        log.insert("end", text + "\n\n")
        log.see("end")
        log.configure(state="disabled")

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

    stop_button = None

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
        if stop_button is not None:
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
            if stop_button is not None:
                stop_button.configure(state="disabled")
            status.set(tr("Ready" if not error and not result[1] else
                       "Session save failed" if not error else "Request failed"))
            if error == "Response stopped":
                status.set(tr("Response stopped"))
            if error:
                if not entry.get() and state["attachment"] is None and state["chat"] is chat:
                    set_attachment(original_attachment)
                    entry.insert(0, msg)
                else:
                    state["drafts"].append((chat, msg, original_attachment))
                    status.set(tr("Failed draft saved for recovery"))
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
        state["chat"], state["dirty"] = empty, False
        set_attachment(None)
        status.set(tr("Ready"))
        log.configure(state="normal")
        log.delete("1.0", "end")
        log.configure(state="disabled")

    def attach_file():
        if state["busy"]:
            return
        filename = filedialog.askopenfilename(title=tr("Attach text file"))
        if not filename:
            return
        path = Path(filename)
        try:
            content = Workspace(path.parent).read(path.name)
            set_attachment(validate_context({"name": path.name, "content": content}))
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror(tr("Attachment failed"), str(exc), parent=root)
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
            set_attachment(file_context(workspace, paths))
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror(tr("Attachment failed"), str(exc), parent=root)
            return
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
            restored_chat = load_session(filename, provider)
            if state["dirty"] and not messagebox.askyesno(
                    tr("Approve"), tr("Discard this unsaved chat?"), parent=root):
                return
            if session:
                if not messagebox.askyesno(tr("Approve"), tr("Replace the autosaved session with this chat?"), parent=root):
                    return
                session_guard.save(restored_chat)
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror("Load failed", str(exc))
            return
        set_attachment(None)
        state["chat"], state["dirty"] = restored_chat, False
        model.set(restored_chat.model)
        log.configure(state="normal")
        log.delete("1.0", "end")
        log.configure(state="disabled")
        for item in restored_chat.messages:
            append(item["role"] + ": " + item["content"])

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

    def save_note():
        content = simpledialog.askstring(tr("Save note"), tr("Note text"), parent=root)
        if content is None:
            return
        try:
            status.set("Saved note " + str(notes.add(content)))
        except (ValueError, OSError, sqlite3.Error) as exc:
            messagebox.showerror("Save failed", str(exc), parent=root)

    ctx = {
        "root": root, "state": state, "model": model, "status": status, "entry": entry,
        "provider": provider, "notes": notes, "memory_db": memory_db, "route_config": route_config,
        "index_db": index_db, "embedding_model": embedding_model, "auto_memory": auto_memory,
        "searx_url": searx_url, "session": session, "stream": stream, "language": language,
        "tr": tr, "set_attachment": set_attachment, "append": append, "background": background,
        "load_chat": load_chat,
    }

    def open_digital_workspace():
        from .clone_ui import open_dialog

        def attach_context(value):
            if state["busy"]:
                return False
            if state["attachment"] is not None and not messagebox.askyesno(
                    tr("Replace attachment"), tr("Replace the pending attachment with these notes?"), parent=root):
                return False
            set_attachment(validate_context(value))
            status.set(tr("Notes attached to next message"))
            return True

        open_dialog(root, attach_context, language)

    menu = tk.Menu(root)
    backup_menu = tk.Menu(menu, tearoff=False)
    backup_menu.add_command(label=tr("Create backup"), command=lambda: panels.export_backup(ctx))
    backup_menu.add_command(label=tr("Restore backup"), command=lambda: panels.import_backup(ctx))
    menu.add_cascade(label=tr("Backup"), menu=backup_menu)
    menu.add_command(label=tr("Digital workspace"), command=open_digital_workspace)
    from .handoff_ui import open_dialog as open_handoff
    menu.add_command(label="Görev devri" if language == "tr" else "Agent handoff",
                     command=lambda: open_handoff(root))
    menu.add_command(label=tr("Find sessions"), command=lambda: panels.find_chats(ctx))
    root.configure(menu=menu)

    if restored:
        state["chat"] = restored
        model.set(restored.model)
        for item in restored.messages:
            append(item["role"] + ": " + item["content"])

    ttk.Button(bar, text=tr("Refresh models"), command=refresh_models).pack(side="left")
    ttk.Button(bar, text=tr("Model details"), command=model_details).pack(side="left", padx=4)
    ttk.Button(controls, text=tr("Send"), command=send).pack(side="left")
    ttk.Button(controls, text=tr("Drafts"), command=lambda: panels.recover_draft(ctx)).pack(side="left")
    if stream:
        stop_button = ttk.Button(controls, text=tr("Stop"), state="disabled", command=stop_stream.set)
        stop_button.pack(side="left", padx=8)
    ttk.Button(controls, text=tr("New chat"), command=clear).pack(side="left", padx=8)
    if notes:
        ttk.Button(controls, text=tr("Save note"), command=save_note).pack(side="left")
        ttk.Button(controls, text=tr("Find notes"), command=lambda: panels.find_notes(ctx)).pack(side="left", padx=8)
    ttk.Button(controls, text=tr("Export chat"), command=export_chat).pack(side="left", padx=8)

    flow_button(tools, text=tr("Local research"), command=lambda: panels.run_research(ctx))
    flow_button(tools, text=tr("Environment check"), command=lambda: panels.check_environment(ctx))
    flow_button(tools, text=tr("Model verification"), command=lambda: panels.check_model(ctx))
    if index_db and embedding_model:
        flow_button(tools, text=tr("Build index"), command=lambda: panels.build_index(ctx))
        flow_button(tools, text=tr("Index status"), command=lambda: panels.index_status(ctx))

    flow_button(file_controls, text=tr("Remove attachment"), command=lambda: None if state["busy"] else set_attachment(None))
    flow_button(file_controls, text=tr("Workspace"), command=lambda: workspace_dialog(provider, model.get(), background, tr))
    flow_button(file_controls, text=tr("Attach file"), command=attach_file)
    flow_button(file_controls, text=tr("Attach files"), command=attach_files)
    flow_button(file_controls, text=tr("Save chat"), command=save_chat)
    flow_button(file_controls, text=tr("Load chat"), command=load_chat)
    flow_button(file_controls, text=tr("Save profile"), command=lambda: panels.save_settings(ctx))
    flow_button(file_controls, text=tr("Set startup profile"), command=lambda: panels.save_settings(ctx, True))

    ttk.Label(frame, textvariable=status).pack(anchor="w")
    entry.bind("<Return>", lambda event: send())
    root.bind("<Control-s>", lambda event: save_chat())
    root.bind("<Control-o>", lambda event: load_chat())
    root.bind("<Control-n>", lambda event: clear())
    root.bind("<Control-l>", lambda event: entry.focus_set())
    if stream:
        root.bind("<Escape>", lambda event: stop_stream.set())

    def close():
        if state["drafts"] and not messagebox.askyesno(
                tr("Approve"), tr("Close and discard recovered drafts?"), parent=root):
            return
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
    from .workspace_ui import workspace_dialog as open_workspace
    return open_workspace(provider, model, background, tr)
