from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.cli import main


class Provider:
    def __init__(self, *args):
        pass

    def models(self):
        return ["one", "two"]

    def chat(self, model, messages):
        return "response from " + model


class CliSessionTests(unittest.TestCase):
    def test_save_failure_keeps_answer_flow(self):
        output = StringIO()
        with tempfile.TemporaryDirectory() as folder:
            unavailable = str(Path(folder) / "missing" / "session.json")
            with (patch("eminhub.cli.Ollama", Provider),
                  patch("sys.argv", ["eminhub", "chat", "--model", "two", "--session", unavailable]),
                  patch("builtins.input", side_effect=["first", "second", "/quit"]),
                  redirect_stdout(output)):
                main()
        self.assertEqual(output.getvalue().count("response from two"), 2)
        self.assertEqual(output.getvalue().count("Session save failed:"), 2)

    def test_chat_resumes_without_model_flag(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.json"
            with patch("eminhub.cli.Ollama", Provider), patch("sys.argv", [
                "eminhub", "chat", "--model", "two", "--session", str(path)
            ]), patch("builtins.input", side_effect=["hello", "/quit"]), redirect_stdout(StringIO()):
                main()
            with patch("eminhub.cli.Ollama", Provider), patch("sys.argv", [
                "eminhub", "chat", "--session", str(path)
            ]), patch("builtins.input", side_effect=["again", "/quit"]), redirect_stdout(StringIO()):
                main()
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["model"], "two")
            self.assertEqual(len(payload["messages"]), 4)
