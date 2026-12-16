"""Desktop controls for the portable workspace contract."""
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from . import clone

def open_dialog(parent, on_context=None, language="en"):
    def tr(en, turkish):
        return turkish if language == "tr" else en
    root = filedialog.askdirectory(parent=parent, title=tr("Select digital workspace", "Dijital çalışma alanını seç"))
    if not root:
        return
    win = tk.Toplevel(parent)
    win.title(tr("Digital workspace", "Dijital çalışma alanı"))
    selected = {"context": None}
    output = tk.Text(win, width=85, height=22, wrap="word")
    output.pack(fill="both", expand=True)
    def show(value):
        output.delete("1.0", "end")
        output.insert("1.0", value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False))
    def guarded(fn):
        def run():
            try:
                fn()
            except (OSError, ValueError, RuntimeError, KeyError) as exc:
                messagebox.showerror(win.title(), str(exc), parent=win)
        return run
    def audit():
        show(clone.audit(root))
    def export():
        data, _, fingerprint = clone.share_snapshot(root)
        review = tk.Toplevel(win)
        review.title(tr("Review export", "Dışa aktarımı incele"))
        view = tk.Text(review, width=90, height=28, wrap="word")
        scroll = ttk.Scrollbar(review, command=view.yview)
        view.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        view.pack(fill="both", expand=True)
        for name, raw in data.items():
            view.insert("end", "\n--- " + name + " ---\n" + raw.decode("utf-8") + "\n")
        view.configure(state="disabled")
        def save():
            try:
                target = filedialog.asksaveasfilename(parent=review, defaultextension=".zip")
                if target:
                    show(clone.export(root, target, True, fingerprint))
                    review.destroy()
            except (OSError, ValueError) as exc:
                messagebox.showerror(review.title(), str(exc), parent=review)
        ttk.Button(review, text=tr("Save reviewed ZIP", "İncelenen ZIP'i kaydet"), command=save).pack()
    def restore():
        source = filedialog.askopenfilename(parent=win, filetypes=[("ZIP", "*.zip")])
        if not source:
            return
        folder = filedialog.askdirectory(parent=win, title="Select parent for a new workspace")
        if not folder:
            return
        name = simpledialog.askstring("Import", "New folder name", parent=win)
        if not name or not name.replace("-", "").replace("_", "").isalnum():
            return
        from pathlib import Path
        dest = Path(folder) / name
        if messagebox.askyesno("Import", "Restore into " + str(dest) + "?", parent=win):
            show(clone.restore(source, dest, True))
    def memory():
        values = []
        for label in ("Topic slug", "Rule", "Reason", "Application"):
            value = simpledialog.askstring("Memory", label, parent=win)
            if not value:
                return
            values.append(value)
        from contextlib import redirect_stdout
        from io import StringIO
        preview = StringIO()
        with redirect_stdout(preview):
            proposals = clone.memory_proposal(root, *values)
        show(preview.getvalue())
        if messagebox.askyesno("Memory", "Apply the displayed memory change?", parent=win):
            clone.apply_batch(clone.Workspace(root), proposals, approved=True)
            show("Memory updated")
    def context():
        raw = simpledialog.askstring("Context", tr("Topics as comma-separated slugs", "Konu adları, virgülle ayır"), parent=win) or ""
        skills = simpledialog.askstring("Context", tr("Skills as comma-separated slugs", "Tarif adları, virgülle ayır"), parent=win) or ""
        split = lambda value: [part.strip() for part in value.split(",") if part.strip()]
        selected["context"] = clone.context_pack(root, split(raw), split(skills))
        show(selected["context"])
    def attach():
        if selected["context"] is None:
            raise ValueError(tr("Preview a context first", "Önce bağlamı önizle"))
        if on_context and on_context(selected["context"]):
            win.destroy()
    def catalog():
        show(json.loads(clone.Workspace(root).read("tools/catalog.json")))
    def assets():
        show(json.loads(clone.Workspace(root).read("assets/manifest.json")))
    def sync():
        from contextlib import redirect_stdout
        from io import StringIO
        buffer = StringIO()
        with redirect_stdout(buffer):
            clone.main(["--root", root, "sync-preview"])
        show(buffer.getvalue())
    bar = ttk.Frame(win)
    bar.pack(fill="x")
    for label, action in ((tr("Audit", "Denetle"), audit), (tr("Memory", "Hafıza"), memory),
                          (tr("Export", "Dışa aktar"), export), (tr("Import", "İçe aktar"), restore),
                          (tr("Context", "Bağlam"), context), (tr("Tools", "Araçlar"), catalog),
                          (tr("Assets", "Varlıklar"), assets), (tr("Git status", "Git durumu"), sync)):
        ttk.Button(bar, text=label, command=guarded(action)).pack(side="left")
    if on_context:
        ttk.Button(win, text=tr("Attach to next message", "Sonraki mesaja ekle"),
                   command=guarded(attach)).pack(anchor="w")
    audit()
    return win
