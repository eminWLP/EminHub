"""Manual task transfer without provider credentials."""
import tkinter as tk
from tkinter import ttk, messagebox
from .handoff import KINDS, STATES, preview


def open_dialog(parent):
    win = tk.Toplevel(parent)
    win.title("Ücretsiz ajanlar · Görev devri")
    win.columnconfigure(1, weight=1)
    win.rowconfigure(11, weight=1)
    ttk.Label(win, text="Kotaları uygulamalardan kontrol edip seç. Otomatik gönderim yok.").grid(
        row=0, columnspan=2, padx=10, pady=8)
    params = {}
    for i, (key, label, choices, labels) in enumerate((
        ("kind", "Görev türü", KINDS, ("Mekanik", "Yerel", "Kod", "İnceleme", "Araştırma", "Tasarım")),
        ("codex", "Codex", STATES, ("Bilinmiyor", "Uygun", "Az", "Tükendi")),
        ("antigravity", "Antigravity", STATES, ("Bilinmiyor", "Uygun", "Az", "Tükendi")),
        ("preferred", "Öncelik", ("auto", "codex", "antigravity"), ("Otomatik", "Codex", "Antigravity")),
    ), 1):
        ttk.Label(win, text=label).grid(row=i, column=0, sticky="w", padx=8)
        box = ttk.Combobox(win, state="readonly", values=labels)
        box.current(0)
        box.grid(row=i, column=1, sticky="ew", padx=8)
        params[key] = lambda b=box, c=choices: c[b.current()]
    for i, (key, label) in enumerate((("goal", "Amaç"), ("done", "Doğrulanan işler"),
                                      ("remaining", "Kalan iş"), ("check", "Kabul testi")), 5):
        ttk.Label(win, text=label).grid(row=i, column=0, sticky="w", padx=8)
        entry = ttk.Entry(win)
        entry.grid(row=i, column=1, sticky="ew", padx=8)
        params[key] = entry.get
    for i, (key, label) in enumerate((("shareable", "Metin paylaşılabilir, dış ajan öner"),
                                      ("urgent", "Acil, düşük kotayı da değerlendir")), 9):
        var = tk.BooleanVar(win, False)
        ttk.Checkbutton(win, text=label, variable=var).grid(row=i, columnspan=2, sticky="w", padx=8)
        params[key] = var.get
    output = tk.Text(win, width=72, height=16, wrap="word", state="disabled")
    output.grid(row=11, columnspan=2, sticky="nsew", padx=8)

    def render():
        output.configure(state="normal")
        output.delete("1.0", "end")
        try:
            output.insert("1.0", preview(**{key: get() for key, get in params.items()}))
        except ValueError as exc:
            messagebox.showerror("Görev devri", str(exc), parent=win)
        finally:
            output.configure(state="disabled")

    ttk.Button(win, text="Önizlemeyi güncelle", command=render).grid(row=12, columnspan=2, pady=8)
    return win
