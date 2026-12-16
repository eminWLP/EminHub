import tkinter as tk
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
