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
