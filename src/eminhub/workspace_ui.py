"""Workspace editor and review dialogs."""
from pathlib import Path
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from .workspace import Workspace, display_diff
from .suggest import suggest
from .batch import propose_batch, apply_batch
from .knowledge import scan_files, search_status
from .checkpoint import create_checkpoint, restore_proposals
from .gui import text_view, set_view_text
from .text_format import editor_text, restore_format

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
        if (editor.get("1.0", "end-1c") != editor_text(baseline["content"]) and
                not messagebox.askyesno(tr("Approve"), tr("Discard unsaved editor changes?"), parent=win)):
            return
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", close_workspace)

    def load(relative=None, line=None):
        if (editor.get("1.0", "end-1c") != editor_text(baseline["content"]) and
                not messagebox.askyesno(tr("Approve"), tr("Discard unsaved editor changes?"), parent=win)):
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

    def browse():
        browser = tk.Toplevel(win)
        browser.title(tr("Browse files"))
        query = ttk.Entry(browser)
        query.pack(fill="x")
        notice = ttk.Label(browser)
        notice.pack(fill="x")
        panel = ttk.Frame(browser)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)
        results = tk.Listbox(panel, width=85, height=20, exportselection=False)
        vertical = ttk.Scrollbar(panel, command=results.yview)
        horizontal = ttk.Scrollbar(panel, orient="horizontal", command=results.xview)
        results.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        results.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        rows = []
        generation = 0

        def show(found, error, request):
            if not browser.winfo_exists() or request != generation:
                return
            if error:
                notice.configure(text=tr("Read failed"))
                messagebox.showerror(tr("Read failed"), error, parent=browser)
                return
            rows[:], limited = found
            notice.configure(text=tr("Results may be incomplete") if limited else
                             ("" if rows else tr("No results")))
            results.delete(0, "end")
            for row in rows:
                suffix = "  (" + str(row["line"]) + ")" if "line" in row else ""
                results.insert("end", row["path"] + suffix)

        def search_files():
            nonlocal generation
            generation += 1
            request = generation
            value = query.get().strip()
            rows.clear()
            results.delete(0, "end")
            notice.configure(text=tr("Searching files"))

            def work():
                if not value:
                    return scan_files(workspace)
                report = search_status(workspace, value, ranked=True)
                return report["rows"], report["limited"]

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

        def focus_results(event):
            if rows:
                results.focus_set()
                results.selection_clear(0, "end")
                results.selection_set(0)
                results.activate(0)
                results.see(0)
            return "break"

        ttk.Button(browser, text=tr("Search files"), command=search_files).pack(side="left")
        ttk.Button(browser, text=tr("Open selected"), command=select_file).pack(side="left")
        query.bind("<Return>", lambda event: search_files())
        query.bind("<Down>", focus_results)
        results.bind("<Return>", select_file)
        browser.bind("<Escape>", lambda event: browser.destroy())
        browser.bind("<Control-f>", lambda event: query.focus_set())
        query.focus_set()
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
                if path.get() == proposal.relative and editor.get("1.0", "end-1c") == editor_text(proposal.replacement):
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
                replacement = restore_format(baseline["content"], replacement)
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

            selections = []
            choices = ttk.Frame(preview)
            choices.pack(fill="x")
            for proposal in proposals:
                selected = tk.BooleanVar(value=bool(proposal.diff))
                selections.append(selected)
                ttk.Checkbutton(choices, text=proposal.relative, variable=selected,
                                state="normal" if proposal.diff else "disabled").pack(anchor="w")

            def apply():
                chosen = [p for p, selected in zip(proposals, selections) if selected.get() and p.diff]
                if not chosen:
                    return
                if not messagebox.askyesno(tr("Approve"), tr("Apply selected changes?"), parent=preview):
                    return
                try:
                    applied = apply_batch(workspace, chosen, approved=True)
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
