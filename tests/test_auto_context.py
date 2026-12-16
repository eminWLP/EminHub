import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
from unittest.mock import patch

from eminhub.context import with_relevant_notes
from eminhub.cli import main
from eminhub.memory import Memory


class Store:
    def __init__(self):
        self.calls = 0

    def retrieve(self, message, limit):
        self.calls += 1
        return [{"id": 3, "content": "relevant " * 3000}]


class AutoContextTests(unittest.TestCase):
    def test_relevant_notes_are_bounded_and_manual_context_wins(self):
        store = Store()
        result = with_relevant_notes(store, "question", {"name": "a.txt", "content": "file"})
        self.assertEqual(result["name"], "a.txt")
        self.assertEqual(len(result["notes"][0]["content"]), 2000)
        manual = {"notes": [{"id": 1, "content": "chosen"}]}
        self.assertEqual(with_relevant_notes(store, "question", manual), manual)
        self.assertEqual(store.calls, 1)

    def test_terminal_chat_receives_matching_note(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "notes.sqlite3"
            Memory(database).add("Python setup note")

            class Provider:
                messages = []

                def __init__(self, *args):
                    pass

                def models(self):
                    return ["local"]

                def chat(self, model, messages):
                    self.messages = messages
                    Provider.messages = messages
                    return "answer"

            with patch("sys.argv", ["eminhub", "chat", "--model", "local",
                                     "--memory-db", str(database), "--auto-memory"]), \
                    patch("eminhub.cli.Ollama", Provider), \
                    patch("builtins.input", side_effect=["Python question", "/quit"]), \
                    redirect_stdout(StringIO()):
                main()
            self.assertIn("Python setup note", Provider.messages[-1]["content"])

    def test_manual_long_note_is_bounded_before_chat(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "notes.sqlite3"
            Memory(database).add("Python " + "x" * 25000)

            class Provider:
                messages = []

                def __init__(self, *args):
                    pass

                def models(self):
                    return ["local"]

                def chat(self, model, messages):
                    Provider.messages = messages
                    return "answer"

            output = StringIO()
            with (patch("sys.argv", ["eminhub", "chat", "--model", "local", "--memory-db", str(database)]),
                  patch("eminhub.cli.Ollama", Provider),
                  patch("builtins.input", side_effect=["/context Python", "question", "/quit"]),
                  redirect_stdout(output)):
                main()
            self.assertIn("answer", output.getvalue())
            self.assertLess(len(Provider.messages[-1]["content"]), 3000)
