from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.batch import select_changes
from eminhub.cli import main
from eminhub.workspace import Workspace


class BatchSelectionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.names = [f"item{i}.txt" for i in range(1, 6)]
        self.ws = Workspace(self.root)
        for name in self.names:
            (self.root / name).write_text("before")
        self.proposals = [self.ws.propose(name, "after" if i else "before")
                          for i, name in enumerate(self.names)]

    def run_cli(self, answers, *options):
        args = ["eminhub", "suggest-batch", "update", "--root", str(self.root),
                "--model", "fake", "--paths", *self.names, "--select", *options]
        output = StringIO()
        with (patch("sys.argv", args), patch("eminhub.cli.propose_batch", return_value=self.proposals),
              patch("builtins.input", side_effect=answers), redirect_stdout(output), redirect_stderr(output)):
            main()
        return output.getvalue()

    def contents(self):
        return [self.ws.read(name) for name in self.names]

    def test_two_of_five_in_review_order(self):
        output = self.run_cli(["5, 2", "APPLY"])
        self.assertIn('Selected: ["item2.txt", "item5.txt"]', output)
        self.assertEqual(self.contents(), ["before", "after", "before", "before", "after"])

    def test_invalid_selections(self):
        for value in ("", "1", "2,2", "2,", "-1", "0", "6", "3.0", "2;3"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                select_changes(self.proposals, value)

    def test_cancel_or_preview(self):
        self.run_cli([], "--dry-run")
        self.run_cli([""])
        self.run_cli(["2", "no"])
        self.assertEqual(self.contents(), ["before"] * 5)

    def test_stale_selection_prevents_first_write(self):
        def respond(prompt):
            if "APPLY" in prompt:
                (self.root / self.names[-1]).write_text("external")
                return "APPLY"
            return "2,5"
        with self.assertRaises(SystemExit) as failure:
            self.run_cli(respond)
        self.assertEqual(failure.exception.code, 1)
        self.assertEqual(self.contents(), ["before"] * 4 + ["external"])
