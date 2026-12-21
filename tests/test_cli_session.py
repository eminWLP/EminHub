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
    def test_thinking_switch_does_not_persist(self):
        for flags, expected in ((["--no-think"], {"think": False}),
                                (["--think"], {"think": True}), ([], {})):
            with (patch("eminhub.cli.Ollama", return_value=Provider()) as build,
                  patch("sys.argv", ["eminhub", "chat", "--model", "one", *flags]),
                  patch("builtins.input", return_value="/quit"), redirect_stdout(StringIO())):
                main()
            self.assertEqual(build.call_args.kwargs, expected)

    def test_loading_another_chat_requires_autosave_confirmation(self):
        from eminhub.chat import Chat
        from eminhub.session import save_session, load_session
        with tempfile.TemporaryDirectory() as folder:
            current, other = Path(folder) / "current.json", Path(folder) / "other.json"
            chat = Chat("two", Provider())
            chat.messages = [{"role": "user", "content": "original"}]
            save_session(current, chat)
            chat.messages = [{"role": "user", "content": "other"}]
            save_session(other, chat)
            with (patch("eminhub.cli.Ollama", Provider),
                  patch("sys.argv", ["eminhub", "chat", "--session", str(current)]),
                  patch("builtins.input", side_effect=["/load " + str(other), "no", "next", "/quit"]),
                  redirect_stdout(StringIO())):
                main()
            self.assertEqual(load_session(current, None).messages[0]["content"], "original")

    def test_interrupt_returns_to_prompt_without_saving_partial_answer(self):
        class Interrupted(Provider):
            calls = 0

            def chat_stream(self, model, messages, on_chunk):
                self.calls += 1
                if self.calls == 1:
                    on_chunk("partial")
                    raise KeyboardInterrupt
                on_chunk("complete")
                return "complete"

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.json"
            output = StringIO()
            with (patch("eminhub.cli.Ollama", Interrupted),
                  patch("sys.argv", ["eminhub", "chat", "--model", "two", "--stream", "--session", str(path)]),
                  patch("builtins.input", side_effect=["first", "second", "/quit"]),
                  redirect_stdout(output)):
                main()
            self.assertIn("Response cancelled", output.getvalue())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["messages"][0]["content"], "second")
    def test_oversized_attachment_fails_when_selected(self):
        class RecordingProvider(Provider):
            requests = []

            def chat(self, model, messages):
                self.requests.append(messages)
                return "answer"

        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "large.txt").write_text("x" * 17000, encoding="utf-8")
            output = StringIO()
            with (patch("eminhub.cli.Ollama", RecordingProvider),
                  patch("sys.argv", ["eminhub", "chat", "--model", "two", "--root", folder]),
                  patch("builtins.input", side_effect=["/attach large.txt", "hello", "/quit"]),
                  redirect_stdout(output)):
                main()
            self.assertIn("Attachment exceeds chat context limit", output.getvalue())
            self.assertEqual(RecordingProvider.requests[-1][-1]["content"], "hello")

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
