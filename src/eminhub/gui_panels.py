"""Secondary dialogs and background actions for the classic EminHub Tk GUI."""
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
import zipfile
from .assistant import ResearchAssistant, evidence_summary
from .context import compact_notes
from .gui_files import load_chat
from .doctor import diagnose, format_report
from .profile import default_profile, save_profile
from .searx import Searx
from .semantic import SemanticIndex
from .session import save_session
from .workspace import Workspace


def export_backup(ctx):
    state, notes, root, tr = ctx["state"], ctx["notes"], ctx["root"], ctx["tr"]
    if state["busy"] or not (state["chat"] or notes):
        return
    filename = filedialog.asksaveasfilename(defaultextension=".zip", filetypes=[("ZIP", "*.zip")], parent=root)
    if not filename:
        return
    profile_file = None
    if messagebox.askyesno(tr("Backup"), tr("Include a profile file? It may contain machine-specific paths."), parent=root):
        profile_file = filedialog.askopenfilename(filetypes=[("JSON", "*.json")], parent=root)
        if not profile_file:
            return
    try:
        from .backup import create_backup
        with tempfile.TemporaryDirectory() as folder:
            chat_path = None
            if state["chat"]:
                chat_path = Path(folder) / "chat.json"
                save_session(chat_path, state["chat"])
            create_backup(filename, session=chat_path, notes=ctx["memory_db"] if notes else None,
                          profile=profile_file)
        messagebox.showinfo(tr("Backup"), tr("Backup created"), parent=root)
    except (OSError, ValueError, sqlite3.Error) as exc:
        messagebox.showerror(tr("Export failed"), str(exc), parent=root)


def import_backup(ctx):
    state, root, tr = ctx["state"], ctx["root"], ctx["tr"]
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
        from .backup import inspect_backup, restore_backup
        summary = inspect_backup(source)
        if not messagebox.askyesno(tr("Approve"),
                                   tr("Restore this backup?") + "\n" + json.dumps(summary, indent=2),
                                   parent=root):
            return
        restore_backup(source, Path(parent) / name)
        messagebox.showinfo(tr("Backup"), tr("Backup restored"), parent=root)
    except (OSError, ValueError, sqlite3.Error, zipfile.BadZipFile) as exc:
        messagebox.showerror(tr("Load failed"), str(exc), parent=root)


def recover_draft(ctx):
    state, root, entry, tr = ctx["state"], ctx["root"], ctx["entry"], ctx["tr"]
    if state["busy"]:
        return
    drafts = [(i, item) for i, item in enumerate(state["drafts"]) if item[0] is state["chat"]]
    if not drafts:
        messagebox.showinfo(tr("Drafts"), tr("No saved drafts for this chat"), parent=root)
        return
    win = tk.Toplevel(root)
    win.title(tr("Drafts"))
    choices = tk.Listbox(win, width=65, height=8)
    choices.pack(fill="both", expand=True)
    for _, (_, message, _) in drafts:
        choices.insert("end", message[:100])

    def restore():
        selected = choices.curselection()
        if not selected or state["busy"]:
            return
        index, item = drafts[selected[0]]
        if item[0] is not state["chat"]:
            win.destroy()
            return
        if entry.get() or state["attachment"] is not None:
            if not messagebox.askyesno(tr("Approve"), tr("Replace current draft?"), parent=win):
                return
        _, message, attachment = state["drafts"].pop(index)
        if entry.get() or state["attachment"] is not None:
            state["drafts"].append((state["chat"], entry.get(), state["attachment"]))
        entry.delete(0, "end")
        entry.insert(0, message)
        ctx["set_attachment"](attachment)
        win.destroy()
        entry.focus_set()

    ttk.Button(win, text=tr("Restore draft"), command=restore).pack()


def run_research(ctx):
    state, root, status, model, tr = ctx["state"], ctx["root"], ctx["status"], ctx["model"], ctx["tr"]
    notes, searx_url, index_db, embedding_model = (
        ctx["notes"], ctx["searx_url"], ctx["index_db"], ctx["embedding_model"])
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
        semantic = (SemanticIndex(workspace, index_db, ctx["provider"], embedding_model, create=False)
                    if index_db and workspace else None)
    except (OSError, ValueError) as exc:
        messagebox.showerror(tr("Workspace failed"), str(exc), parent=root)
        return
    assistant = ResearchAssistant(ctx["provider"], model.get(), workspace, notes, semantic,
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
                    ctx["append"]("Research question: " + question)
                    ctx["append"](evidence_summary(evidence, tr))
                    ctx["append"]("EminHub: " + answer)

            ctx["background"](lambda: assistant.answer(question, steps, approved=True), finished)

        ttk.Button(preview, text=tr("Approve and answer"), command=approve).pack()

    ctx["background"](lambda: assistant.plan(question), planned)


def model_details(ctx):
    state, model, tr = ctx["state"], ctx["model"], ctx["tr"]
    if state["busy"] or not model.get():
        return
    selected = model.get()
    state["busy"] = True

    def finished(info, error):
        state["busy"] = False
        if error:
            messagebox.showerror(tr("Model details"), error, parent=ctx["root"])
        else:
            messagebox.showinfo(tr("Model details"), json.dumps(info, ensure_ascii=False, indent=2), parent=ctx["root"])

    ctx["background"](lambda: ctx["provider"].model_info(selected), finished)


def check_environment(ctx):
    state, root, status, tr = ctx["state"], ctx["root"], ctx["status"], ctx["tr"]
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

    ctx["background"](lambda: diagnose(ctx["provider"], index_database=ctx["index_db"]), finished)


def check_model(ctx):
    state, root, status, model, tr = ctx["state"], ctx["root"], ctx["status"], ctx["model"], ctx["tr"]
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

    ctx["background"](lambda: live_smoke(ctx["provider"], selected), finished)


def build_index(ctx):
    state, root, status, tr = ctx["state"], ctx["root"], ctx["status"], ctx["tr"]
    if state["busy"] or not ctx["index_db"] or not ctx["embedding_model"]:
        return
    folder = filedialog.askdirectory(title=tr("Select workspace for semantic index"))
    if not folder:
        return
    if not messagebox.askyesno(
        tr("Build index"), tr("Send workspace text to the local embedding model and update the configured index?"),
        parent=root,
    ):
        return
    try:
        index = SemanticIndex(Workspace(folder), ctx["index_db"], ctx["provider"], ctx["embedding_model"])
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

    ctx["background"](lambda emit: index.build(progress=emit, cancelled=cancel.is_set), finished, progress)


def index_status(ctx):
    state, root, status, tr = ctx["state"], ctx["root"], ctx["status"], ctx["tr"]
    if state["busy"]:
        return
    folder = filedialog.askdirectory(title=tr("Select indexed workspace"))
    if not folder:
        return
    try:
        index = SemanticIndex(Workspace(folder), ctx["index_db"], ctx["provider"], ctx["embedding_model"], create=False)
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

    ctx["background"](index.status, finished)


def find_notes(ctx):
    state, notes, root, status, tr = ctx["state"], ctx["notes"], ctx["root"], ctx["status"], ctx["tr"]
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
        ctx["set_attachment"]({"notes": compact_notes([matches[selected[0]]])})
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
                preview = notes.preview_import(filename, reviewed=True)
                snapshot = preview.pop("snapshot")
                copy_conflicts = False
                if preview["conflicts"]:
                    copy_conflicts = messagebox.askyesno(
                        tr("Approve"), tr("Copy conflicting notes to new IDs?") + "\n" +
                        str(preview["conflicts"][:20]), parent=win)
                    if not copy_conflicts:
                        return
                if not messagebox.askyesno(tr("Approve"), tr("Import notes from this backup?") +
                                           "\n" + json.dumps(preview), parent=win):
                    return
                count = notes.import_file(filename, copy_conflicts=copy_conflicts, expected_snapshot=snapshot)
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


def find_chats(ctx):
    state, root, tr = ctx["state"], ctx["root"], ctx["tr"]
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
                load_chat(ctx, filename)

        ttk.Button(win, text=tr("Open selected"), command=open_selected).pack()

    ctx["background"](lambda: find_sessions(folder, query), finished)


def save_settings(ctx, use_default=False):
    state, root, status, tr = ctx["state"], ctx["root"], ctx["status"], ctx["tr"]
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
    settings = {"language": ctx["language"], "stream": ctx["stream"], "auto_memory": ctx["auto_memory"]}
    for key, value in (("model", ctx["model"].get()), ("memory_db", ctx["memory_db"]),
                       ("route_config", ctx["route_config"]), ("index_db", ctx["index_db"]),
                       ("embedding_model", ctx["embedding_model"]), ("searx_url", ctx["searx_url"]),
                       ("session", ctx["session"])):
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
