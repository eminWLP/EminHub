"""Workspace editor and review dialogs."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from .gui import set_view_text, text_view
from .text_format import editor_text
from .workspace import Workspace
from .workspace_ui_actions import (
    backup_file, batch_suggestion, model_suggestion, open_browser, restore_backup, review_change,
)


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

    def confirm_discard():
        return (editor.get("1.0", "end-1c") == editor_text(baseline["content"])
                or messagebox.askyesno(tr("Approve"), tr("Discard unsaved editor changes?"), parent=win))

    def close_workspace():
        if confirm_discard():
            win.destroy()

    win.protocol("WM_DELETE_WINDOW", close_workspace)

    def load(relative=None, line=None):
        if not confirm_discard():
            return
        try:
            selected = relative or path.get()
            data = workspace.read(selected)
            path.delete(0, "end")
            path.insert(0, selected)
            set_view_text(editor, editor_text(data))
            baseline["content"] = data
            baseline["path"] = selected
            if line:
                editor.mark_set("insert", str(line) + ".0")
                editor.see("insert")
        except (OSError, ValueError, UnicodeError) as exc:
            messagebox.showerror(tr("Read failed"), str(exc), parent=win)

    ctx = {
        "win": win, "workspace": workspace, "path": path, "editor": editor, "baseline": baseline,
        "provider": provider, "model": model, "background": background, "tr": tr,
        "load": load, "text_view": text_view, "set_view_text": set_view_text,
    }
    controls = ttk.Frame(win)
    controls.pack(fill="x")
    ttk.Button(controls, text=tr("Load existing"), command=load).pack(side="left")
    ttk.Button(controls, text=tr("Browse files"), command=lambda: open_browser(ctx)).pack(side="left", padx=8)
    ttk.Button(controls, text=tr("Review change"), command=lambda: review_change(ctx)).pack(side="left", padx=8)
    ttk.Button(controls, text=tr("Ask model"), command=lambda: model_suggestion(ctx)).pack(side="left")
    ttk.Button(controls, text=tr("Batch suggestion"), command=lambda: batch_suggestion(ctx)).pack(side="left")

    backup_controls = ttk.Frame(win)
    backup_controls.pack(fill="x")
    ttk.Button(backup_controls, text=tr("Backup file"), command=lambda: backup_file(ctx)).pack(side="left")
    ttk.Button(backup_controls, text=tr("Restore backup"), command=lambda: restore_backup(ctx)).pack(side="left")
