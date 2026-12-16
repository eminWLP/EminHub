from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.cli import main
from eminhub.workspace import Workspace


class Provider:
    def __init__(self, *args):
        self.calls = 0

    def chat(self, model, messages):
        self.calls += 1
        if self.calls == 1:
            return '{"steps":[{"tool":"read_file","argument":"guide.txt"}]}'
        return "Answer from local source"


class CliResearchTests(unittest.TestCase):
    def test_second_round_requires_approval_and_receives_prior_evidence(self):
        class IterativeProvider(Provider):
            prior_seen = False

            def chat(self, model, messages):
                self.calls += 1
                if self.calls == 1:
                    return '{"steps":[{"tool":"read_file","argument":"guide.txt"}]}'
                if self.calls == 2:
                    return "first answer"
                if self.calls == 3:
                    IterativeProvider.prior_seen = any("local text" in m["content"] for m in messages)
                    return '{"steps":[{"tool":"read_file","argument":"other.txt"}]}'
                raise AssertionError("Unapproved second round executed")

        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "guide.txt").write_text("local text", encoding="utf-8")
            with patch("sys.argv", ["eminhub", "ask", "--root", folder, "--model", "local",
                                     "--rounds", "2", "question"]), \
                    patch("eminhub.cli.Ollama", IterativeProvider), \
                    patch("builtins.input", side_effect=["yes", "no"]), redirect_stdout(StringIO()):
                main()
            self.assertTrue(IterativeProvider.prior_seen)

    def test_disapproval_prevents_file_read(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "guide.txt").write_text("private text", encoding="utf-8")
            with patch("sys.argv", ["eminhub", "ask", "--root", folder,
                                     "--model", "local", "question"]), \
                    patch("eminhub.cli.Ollama", Provider), \
                    patch("builtins.input", return_value="no"), \
                    patch.object(Workspace, "read", side_effect=AssertionError("read before approval")), \
                    redirect_stdout(StringIO()):
                main()

    def test_approval_reads_and_reports_actual_source(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "guide.txt").write_text("local text", encoding="utf-8")
            output = StringIO()
            with patch("sys.argv", ["eminhub", "ask", "--root", folder,
                                     "--model", "local", "question"]), \
                    patch("eminhub.cli.Ollama", Provider), \
                    patch("builtins.input", return_value="yes"), redirect_stdout(output):
                main()
            self.assertIn("Answer from local source", output.getvalue())
            self.assertIn("file: guide.txt", output.getvalue())
