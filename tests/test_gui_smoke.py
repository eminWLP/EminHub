import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from eminhub.gui import launch


class Provider:
    def models(self):
        return ["local"]


class GuiSmokeTests(unittest.TestCase):
    def test_desktop_window_and_controls(self):
        original = tk.Tk.mainloop
        observed = []

        def inspect(widget):
            try:
                observed.append(widget.cget("text"))
            except tk.TclError:
                pass
            for child in widget.winfo_children():
                inspect(child)

        def short_mainloop(root):
            root.after(200, lambda: (inspect(root), root.quit()))
            original(root)
            root.destroy()

        try:
            with patch.object(tk.Tk, "mainloop", short_mainloop):
                launch(Provider())
        except tk.TclError:
            self.skipTest("No desktop display available")
        self.assertIn("Local research", observed)
        self.assertIn("Workspace", observed)
        self.assertIn("Refresh models", observed)

    def test_model_switch_keeps_conversation(self):
        class RecordingProvider(Provider):
            requests = []

            def models(self):
                return ["local", "second"]

            def chat(self, model, messages):
                self.requests.append((model, messages))
                return "ok"

        provider = RecordingProvider()
        observed = []
        original = tk.Tk.mainloop

        def find(root, cls, label=None):
            for child in root.winfo_children():
                if (isinstance(child, cls) and (cls is not ttk.Entry or not isinstance(child, ttk.Combobox))
                        and (label is None or child.cget("text") == label)):
                    return child
                found = find(child, cls, label)
                if found:
                    return found
            return None

        def short_mainloop(root):
            def first():
                if not find(root, ttk.Combobox).get():
                    root.after(20, first)
                    return
                entry = find(root, ttk.Entry)
                entry.insert(0, "first")
                find(root, ttk.Button, "Send").invoke()

            def second():
                if len(provider.requests) < 1:
                    root.after(20, second)
                    return
                selector = find(root, ttk.Combobox)
                selector.set("second")
                entry = find(root, ttk.Entry)
                entry.insert(0, "second")
                find(root, ttk.Button, "Send").invoke()
                root.after(100, root.quit)

            root.after(100, first)
            root.after(180, second)
            root.after(500, lambda: observed.append((find(root, ttk.Combobox).get(),
                                                     find(root, ttk.Entry).get())))
            root.after(2000, root.quit)
            original(root)
            root.destroy()

        try:
            with patch.object(tk.Tk, "mainloop", short_mainloop):
                launch(provider)
        except tk.TclError:
            self.skipTest("No desktop display available")
        self.assertTrue(provider.requests, observed)
        self.assertEqual(provider.requests[-1][0], "second")
        self.assertEqual(len(provider.requests[-1][1]), 3)
