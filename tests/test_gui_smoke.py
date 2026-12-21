import tkinter as tk
import gc
import time
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.gui import launch, workspace_dialog
from eminhub.chat import Chat
from eminhub.session import load_session, save_session


class Provider:
    def models(self):
        return ["local"]


class GuiSmokeTests(unittest.TestCase):
    def test_profile_and_shortcuts_at_windows_scaling_levels(self):
        observations = []

        def inspect(root):
            try:
                for factor in (1.25, 1.5):
                    root.tk.call("tk", "scaling", factor * 96 / 72)
                    root.geometry("960x720")
                    root.update_idletasks()
                    observations.append((root.title(), all(root.bind(key) for key in
                        ("<Control-s>", "<Control-o>", "<Control-n>", "<Control-l>", "<Escape>"))))
            finally:
                for callback in root.tk.call("after", "info"):
                    root.after_cancel(callback)
                root.destroy()

        with patch.object(tk.Tk, "mainloop", inspect):
            try:
                launch(Provider(), language="tr", stream=True, profile_path="demo.json")
            except tk.TclError as exc:
                if "display" in str(exc):
                    self.skipTest(str(exc))
                raise
        self.assertEqual(observations, [("EminHub · Profil · demo.json", True)] * 2)

    def tearDown(self):
        # Release Tk objects on the thread that created the interpreter.
        gc.collect()

    def test_unsaved_chat_is_preserved_when_new_chat_declined(self):
        class ChatProvider(Provider):
            def chat(self, model, messages):
                return "answer"

        original = tk.Tk.mainloop
        errors = []
        def widgets(root, cls):
            found = []
            for child in root.winfo_children():
                if isinstance(child, cls):
                    found.append(child)
                found.extend(widgets(child, cls))
            return found

        def short_mainloop(root):
            def send():
                try:
                    next(w for w in widgets(root, ttk.Entry) if type(w) is ttk.Entry).insert(0, "hello")
                    next(b for b in widgets(root, ttk.Button) if b.cget("text") == "Send").invoke()
                except Exception as exc:
                    errors.append(exc)
                    root.quit()
            def discard():
                try:
                    next(b for b in widgets(root, ttk.Button) if b.cget("text") == "New chat").invoke()
                except Exception as exc:
                    errors.append(exc)
                finally:
                    root.quit()
            root.after(100, send)
            root.after(500, discard)
            original(root)
            for callback in root.tk.call("after", "info"):
                root.after_cancel(callback)
            root.destroy()

        try:
            with (patch.object(tk.Tk, "mainloop", short_mainloop),
                  patch.object(messagebox, "askyesno", return_value=False) as confirm):
                launch(ChatProvider())
        except tk.TclError:
            self.skipTest("No desktop display available")
        self.assertEqual(errors, [])
        self.assertTrue(confirm.called)

    def test_toolbar_wraps_when_window_shrinks(self):
        from eminhub.gui import flow_button
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("No desktop display available")
        try:
            frame = ttk.Frame(root)
            frame.pack(fill="x")
            buttons = [flow_button(frame, text="Toolbar action " + str(i)) for i in range(5)]
            root.geometry("1000x300")
            root.update()
            wide = int(buttons[-1].grid_info()["row"])
            root.geometry("300x300")
            root.update()
            narrow = int(buttons[-1].grid_info()["row"])
            self.assertGreater(narrow, wide)
        finally:
            root.destroy()

    def test_backup_menu_exports_selected_notes(self):
        original = tk.Tk.mainloop
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "notes.sqlite3"
            destination = Path(folder) / "backup.zip"
            from eminhub.memory import Memory
            from eminhub.backup import restore_backup
            Memory(database).add("private note")

            def short_mainloop(root):
                def exercise():
                    try:
                        menu = root.nametowidget(root.cget("menu"))
                        backup = root.nametowidget(menu.entrycget("Backup", "menu"))
                        backup.invoke(0)
                    finally:
                        root.quit()
                root.after(100, exercise)
                original(root)
                for callback in root.tk.call("after", "info"):
                    root.after_cancel(callback)
                root.destroy()

            try:
                with (patch.object(tk.Tk, "mainloop", short_mainloop),
                      patch.object(filedialog, "asksaveasfilename", return_value=str(destination)),
                      patch.object(messagebox, "askyesno", return_value=False),
                      patch.object(messagebox, "showinfo")):
                    launch(Provider(), memory_db=database)
            except tk.TclError:
                self.skipTest("No desktop display available")
            restore_backup(destination, Path(folder) / "restored")
            self.assertTrue((Path(folder) / "restored/notes.json").is_file())

    def test_new_chat_does_not_overwrite_when_declined(self):
        original = tk.Tk.mainloop
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "session.json"
            chat = Chat("local", Provider())
            chat.messages = [{"role": "user", "content": "keep this"}]
            save_session(session, chat)

            def find(widget):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Button) and child.cget("text") == "New chat":
                        return child
                    result = find(child)
                    if result:
                        return result

            def short_mainloop(root):
                root.after(100, lambda: (find(root).invoke(), root.quit()))
                original(root)
                for callback in root.tk.call("after", "info"):
                    root.after_cancel(callback)
                root.destroy()

            try:
                with (patch.object(tk.Tk, "mainloop", short_mainloop),
                      patch.object(messagebox, "askyesno", return_value=False) as confirm):
                    launch(Provider(), session=session)
            except tk.TclError:
                self.skipTest("No desktop display available")
            self.assertTrue(confirm.called)
            self.assertEqual(load_session(session, Provider()).messages[0]["content"], "keep this")

    def test_note_manager_deletes_only_selected_note(self):
        from eminhub.memory import Memory
        original = tk.Tk.mainloop
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "notes.sqlite3"
            notes = Memory(database)
            notes.add("first")
            notes.add("second")
            errors = []

            def find(widget, cls, label=None):
                for child in widget.winfo_children():
                    if isinstance(child, cls) and (label is None or child.cget("text") == label):
                        return child
                    result = find(child, cls, label)
                    if result:
                        return result

            def short_mainloop(root):
                def exercise():
                    try:
                        find(root, ttk.Button, "Find notes").invoke()
                        find(root, ttk.Button, "Delete note").invoke()
                    except Exception as exc:
                        errors.append(exc)
                    finally:
                        root.quit()

                root.after(100, exercise)
                original(root)
                for callback in root.tk.call("after", "info"):
                    root.after_cancel(callback)
                root.destroy()

            try:
                with (patch.object(tk.Tk, "mainloop", short_mainloop),
                      patch.object(simpledialog, "askstring", return_value=""),
                      patch.object(messagebox, "askyesno", return_value=True)):
                    launch(Provider(), memory_db=database)
            except tk.TclError:
                self.skipTest("No desktop display available")
            self.assertEqual(errors, [])
            self.assertEqual([n["content"] for n in notes.search()], ["first"])

    def test_workspace_browser_opens_selected_file(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("No desktop display available")
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "guide.txt").write_text("guide content", encoding="utf-8")

            def find(widget, cls, label=None):
                for child in widget.winfo_children():
                    if isinstance(child, cls) and (label is None or child.cget("text") == label):
                        return child
                    result = find(child, cls, label)
                    if result:
                        return result

            try:
                with patch.object(filedialog, "askdirectory", return_value=folder):
                    pending = []
                    workspace_dialog(background=lambda work, done: pending.append((work, done)))
                find(root, ttk.Button, "Browse files").invoke()
                choices = find(root, tk.Listbox)
                browser = choices.winfo_toplevel()
                query = find(browser, ttk.Entry)
                button = find(browser, ttk.Button, "Search files")
                self.assertTrue(query.bind("<Down>"))
                self.assertTrue(choices.bind("<Return>"))
                self.assertTrue(browser.bind("<Escape>"))
                work, done = pending.pop()
                done(work(), None)
                self.assertEqual(choices.get(0), "guide.txt")
                query.insert(0, "missing")
                button.invoke()
                self.assertEqual(choices.size(), 0)
                stale, old_callback = pending.pop()
                query.delete(0, "end")
                query.insert(0, "guide")
                button.invoke()
                work, done = pending.pop()
                done(work(), None)
                old_callback(stale(), None)
                self.assertEqual(choices.get(0), "guide.txt  (1)")
                choices.selection_set(0)
                find(root, ttk.Button, "Open selected").invoke()
                editor = find(root, tk.Text)
                self.assertEqual(editor.get("1.0", "end-1c"), "guide content")
                editor.insert("end", " edited")
                with patch.object(messagebox, "askyesno", return_value=False) as confirm:
                    find(root, ttk.Button, "Load existing").invoke()
                self.assertTrue(confirm.called)
                self.assertEqual(editor.get("1.0", "end-1c"), "guide content edited")
                window = editor.winfo_toplevel()
                callback = window.protocol("WM_DELETE_WINDOW")
                with patch.object(messagebox, "askyesno", return_value=False) as confirm_close:
                    window.tk.call(callback)
                self.assertTrue(confirm_close.called)
                self.assertTrue(window.winfo_exists())
            finally:
                root.destroy()

    def test_streamed_desktop_response(self):
        class StreamProvider(Provider):
            def chat_stream(self, model, messages, on_chunk):
                on_chunk("hello ")
                on_chunk("world")
                return "hello world"

        original = tk.Tk.mainloop
        observed = []

        def find(widget, cls, label=None):
            for child in widget.winfo_children():
                if (isinstance(child, cls) and not (cls is ttk.Entry and isinstance(child, ttk.Combobox))
                        and (label is None or child.cget("text") == label)):
                    return child
                result = find(child, cls, label)
                if result:
                    return result

        def short_mainloop(root):
            def send():
                find(root, ttk.Entry).insert(0, "question")
                find(root, ttk.Button, "Send").invoke()

            deadline = time.monotonic() + 10

            def check():
                content = find(root, tk.Text).get("1.0", "end")
                if "hello world" in content or time.monotonic() >= deadline:
                    observed.append(content)
                    root.quit()
                else:
                    root.after(30, check)

            root.after(100, send)
            root.after(150, check)
            original(root)
            for callback in root.tk.call("after", "info"):
                root.after_cancel(callback)
            root.destroy()

        try:
            with patch.object(tk.Tk, "mainloop", short_mainloop):
                launch(StreamProvider(), stream=True)
        except tk.TclError:
            self.skipTest("No desktop display available")
        self.assertIn("hello world", observed[0])

    def test_build_index_from_desktop(self):
        class EmbedProvider(Provider):
            def embed(self, model, texts):
                return [[0.1, 0.2] for _ in texts]

            def model_digest(self, model):
                return "a" * 64

        original = tk.Tk.mainloop
        with tempfile.TemporaryDirectory() as folder:
            root_path = Path(folder) / "workspace"
            root_path.mkdir()
            (root_path / "guide.txt").write_text("guide", encoding="utf-8")
            database = Path(folder) / "index.sqlite3"

            def find(widget):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Button) and child.cget("text") == "Build index":
                        return child
                    result = find(child)
                    if result:
                        return result
                return None

            def short_mainloop(root):
                root.after(100, lambda: find(root).invoke())
                deadline = time.monotonic() + 10

                def wait_for_report():
                    if report.called or time.monotonic() >= deadline:
                        root.quit()
                    else:
                        root.after(30, wait_for_report)

                root.after(30, wait_for_report)
                original(root)
                for callback in root.tk.call("after", "info"):
                    root.after_cancel(callback)
                root.destroy()

            try:
                with (patch.object(tk.Tk, "mainloop", short_mainloop),
                      patch.object(filedialog, "askdirectory", return_value=str(root_path)),
                      patch.object(messagebox, "askyesno", return_value=True),
                      patch.object(messagebox, "showinfo") as report):
                    launch(EmbedProvider(), index_db=database, embedding_model="embedding")
            except tk.TclError:
                self.skipTest("No desktop display available")
            self.assertTrue(report.called)
            from eminhub.semantic import SemanticIndex
            from eminhub.workspace import Workspace
            self.assertEqual(SemanticIndex(Workspace(root_path), database, EmbedProvider(),
                                           "embedding").status()["chunks"], 1)

    def test_desktop_session_resumes_and_autosaves(self):
        class ChatProvider(Provider):
            def chat(self, model, messages):
                return "saved answer"

        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "desktop.json"
            existing = Chat("local", ChatProvider())
            existing.messages = [{"role": "user", "content": "earlier"},
                                 {"role": "assistant", "content": "earlier answer"}]
            save_session(session, existing)
            original = tk.Tk.mainloop

            def find(widget, cls, label=None):
                for child in widget.winfo_children():
                    if (isinstance(child, cls) and (cls is not ttk.Entry or not isinstance(child, ttk.Combobox))
                            and (label is None or child.cget("text") == label)):
                        return child
                    found = find(child, cls, label)
                    if found:
                        return found
                return None

            def short_mainloop(root):
                def send():
                    if not find(root, ttk.Combobox).get():
                        root.after(20, send)
                        return
                    find(root, ttk.Entry).insert(0, "new question")
                    find(root, ttk.Button, "Send").invoke()

                root.after(80, send)
                root.after(450, root.quit)
                original(root)
                for callback in root.tk.call("after", "info"):
                    root.after_cancel(callback)
                root.destroy()

            try:
                with patch.object(tk.Tk, "mainloop", short_mainloop):
                    launch(ChatProvider(), session=session)
            except tk.TclError:
                self.skipTest("No desktop display available")
            messages = load_session(session, ChatProvider()).messages
            self.assertEqual(len(messages), 4)
            self.assertEqual(messages[-1]["content"], "saved answer")

    def test_notes_research_without_workspace_folder(self):
        class ResearchProvider(Provider):
            def chat(self, model, messages):
                return '{"steps":[{"tool":"recall_notes","argument":"hello"}]}' if len(messages) == 2 else "Found note"

        original = tk.Tk.mainloop
        with tempfile.TemporaryDirectory() as folder:
            from eminhub.memory import Memory
            database = Path(folder) / "notes.sqlite3"
            Memory(database).add("hello from a note")
            observed = []

            def find_button(widget, label):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Button) and child.cget("text") == label:
                        return child
                    found = find_button(child, label)
                    if found:
                        return found
                return None

            def short_mainloop(root):
                root.after(100, lambda: find_button(root, "Local research").invoke())

                def approve():
                    button = find_button(root, "Approve and answer")
                    if button:
                        button.invoke()
                    else:
                        root.after(20, approve)

                root.after(180, approve)

                def finish():
                    def collect(widget):
                        if isinstance(widget, tk.Text):
                            observed.append(widget.get("1.0", "end"))
                        for child in widget.winfo_children():
                            collect(child)
                    collect(root)
                    root.quit()

                root.after(700, finish)
                original(root)
                root.destroy()

            try:
                with (patch.object(tk.Tk, "mainloop", short_mainloop),
                      patch.object(simpledialog, "askstring", return_value="What is saved?"),
                      patch.object(messagebox, "askyesno", return_value=False),
                      patch.object(filedialog, "askdirectory", side_effect=AssertionError("Folder requested"))):
                    launch(ResearchProvider(), initial_model="local", memory_db=database)
            except tk.TclError:
                self.skipTest("No desktop display available")
            self.assertTrue(any("Found note" in value and "note: 1" in value for value in observed))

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
            for callback in root.tk.call("after", "info"):
                root.after_cancel(callback)
            root.destroy()

        try:
            with patch.object(tk.Tk, "mainloop", short_mainloop):
                launch(provider)
        except tk.TclError:
            self.skipTest("No desktop display available")
        self.assertTrue(provider.requests, observed)
        self.assertEqual(provider.requests[-1][0], "second")
        self.assertEqual(len(provider.requests[-1][1]), 3)

class DraftRecoveryTests(unittest.TestCase):
    def test_failed_send_keeps_new_draft_and_attachment_separate(self):
        import threading
        release = threading.Event()
        started = threading.Event()
        observed = []
        class Failing(Provider):
            def chat(self, model, messages):
                started.set()
                release.wait(3)
                raise RuntimeError("failed")
        original = tk.Tk.mainloop
        def find(root, cls, label=None):
            for child in root.winfo_children():
                if isinstance(child, cls) and (label is None or child.cget("text") == label):
                    if cls is not ttk.Entry or not isinstance(child, ttk.Combobox):
                        return child
                found = find(child, cls, label)
                if found:
                    return found
            return None
        def loop(root):
            def begin():
                selector = find(root, ttk.Combobox)
                if not selector.get():
                    root.after(20, begin)
                    return
                entry = find(root, ttk.Entry)
                entry.insert(0, "first")
                find(root, ttk.Button, "Send").invoke()
                root.after(20, type_next)
            def type_next():
                if not started.is_set():
                    root.after(20, type_next)
                    return
                find(root, ttk.Entry).insert(0, "second")
                release.set()
                root.after(150, recover)
            def recover():
                find(root, ttk.Button, "Drafts").invoke()
                choices = find(root, tk.Listbox)
                if choices:
                    choices.selection_set(0)
                    find(root, ttk.Button, "Restore draft").invoke()
                    observed.append(find(root, ttk.Entry).get())
                    find(root, ttk.Button, "Drafts").invoke()
                    find(root, tk.Listbox).selection_set(0)
                    find(root, ttk.Button, "Restore draft").invoke()
                    observed.append(find(root, ttk.Entry).get())
                root.quit()
            root.after(100, begin)
            root.after(4000, root.quit)
            original(root)
            release.set()
            for callback in root.tk.call("after", "info"):
                root.after_cancel(callback)
            root.destroy()
        try:
            with patch.object(tk.Tk, "mainloop", loop), patch.object(messagebox, "askyesno", return_value=True):
                launch(Failing())
        except tk.TclError:
            self.skipTest("No desktop display available")
        self.assertEqual(observed, ["first", "second"])
