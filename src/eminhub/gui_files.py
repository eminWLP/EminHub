"""Attachments and session files for the classic desktop client."""
from pathlib import Path
from tkinter import filedialog, messagebox
from .chat import validate_context
from .context import file_context
from .session import export_chat_markdown, load_session, save_session
from .workspace import Workspace


def attach_file(ctx):
    state, tr, root = ctx["state"], ctx["tr"], ctx["root"]
    if state["busy"]:
        return
    filename = filedialog.askopenfilename(title=tr("Attach text file"))
    if not filename:
        return
    path = Path(filename)
    try:
        content = Workspace(path.parent).read(path.name)
        ctx["set_attachment"](validate_context({"name": path.name, "content": content}))
    except (OSError, ValueError, UnicodeError) as exc:
        messagebox.showerror(tr("Attachment failed"), str(exc), parent=root)
        return
    ctx["status"].set("Attached: " + path.name)


def attach_files(ctx):
    state, tr, root = ctx["state"], ctx["tr"], ctx["root"]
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
        ctx["set_attachment"](file_context(workspace, paths))
    except (OSError, ValueError, UnicodeError) as exc:
        messagebox.showerror(tr("Attachment failed"), str(exc), parent=root)
        return
    ctx["status"].set("Attached " + str(len(paths)) + " files")


def save_chat(ctx):
    state, session_guard = ctx["state"], ctx["guard"]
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


def load_chat(ctx, filename=None):
    state, tr, root = ctx["state"], ctx["tr"], ctx["root"]
    if state["busy"]:
        return
    session_guard, log = ctx["guard"], ctx["log"]
    filename = filename or filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
    if not filename:
        return
    try:
        restored_chat = load_session(filename, ctx["provider"])
        if state["dirty"] and not messagebox.askyesno(
                tr("Approve"), tr("Discard this unsaved chat?"), parent=root):
            return
        if session_guard:
            if not messagebox.askyesno(tr("Approve"), tr("Replace the autosaved session with this chat?"), parent=root):
                return
            session_guard.save(restored_chat)
    except (OSError, ValueError, UnicodeError) as exc:
        messagebox.showerror("Load failed", str(exc))
        return
    ctx["set_attachment"](None)
    state["chat"], state["dirty"] = restored_chat, False
    ctx["model"].set(restored_chat.model)
    log.configure(state="normal")
    log.delete("1.0", "end")
    log.configure(state="disabled")
    for item in restored_chat.messages:
        ctx["append"](item["role"] + ": " + item["content"])


def export_chat(ctx):
    state, root, tr = ctx["state"], ctx["root"], ctx["tr"]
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
        ctx["status"].set("Exported: " + filename)
