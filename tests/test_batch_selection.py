from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.batch import select_changes
from eminhub.checkpoint import create_checkpoint, write_journal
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

    def checkpoint_cli(self, action, source, answers, *options):
        args = ["eminhub", "checkpoint", action, str(source), "--root", str(self.root),
                "--select", *options]
        output = StringIO()
        with (patch("sys.argv", args), patch("builtins.input", side_effect=answers),
              redirect_stdout(output), redirect_stderr(output)):
            main()
        return output.getvalue()

    def test_restore_preserves_unselected_external_edit(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "checkpoint.json"
            create_checkpoint(self.ws, self.names, source)
            for name in self.names[1:]:
                (self.root / name).write_bytes(b"changed")
            self.checkpoint_cli("restore", source, [], "--dry-run")
            self.checkpoint_cli("restore", source, [""])
            self.assertEqual(self.contents(), ["before"] + ["changed"] * 4)
            def respond(prompt):
                if "APPLY" in prompt:
                    (self.root / self.names[2]).write_bytes(b"external")
                    return "APPLY"
                return "5,2"
            output = self.checkpoint_cli("restore", source, respond)
            self.assertIn('Selected: ["item2.txt", "item5.txt"]', output)
            self.assertEqual(self.contents(), ["before", "before", "external", "changed", "before"])

    def test_recover_numbers_only_safe_reversions(self):
        journal = self.root / "journal.json"
        write_journal(self.ws, self.proposals, dict.fromkeys(self.names, b"before"), journal)
        for name in self.names[1:]:
            (self.root / name).write_bytes(b"after")
        (self.root / self.names[1]).write_bytes(b"external")
        output = self.checkpoint_cli("recover", journal, ["2", "APPLY"])
        self.assertIn('Manual review required: ["item2.txt"]', output)
        self.assertIn('[2] "item4.txt"', output)
        self.assertEqual(self.contents(), ["before", "external", "after", "before", "after"])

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

    def test_pending_summary_is_read_only_and_omits_content(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "eminhub-recovery-case"
            directory.mkdir()
            journal = directory / "journal.json"
            write_journal(self.ws, self.proposals, dict.fromkeys(self.names, b"before"), journal)
            args = ["eminhub", "checkpoint", "pending", "--root", str(self.root)]

            def pending(*options):
                output = StringIO()
                with (patch("sys.argv", args + list(options)), redirect_stdout(output),
                      patch("eminhub.checkpoint.tempfile.gettempdir", return_value=tmp),
                      patch("eminhub.workspace.Workspace.propose", side_effect=AssertionError)):
                    main()
                return json.loads(output.getvalue())

            self.assertEqual(pending(), [str(journal)])
            self.assertEqual(pending("--summary")[0]["status"], "clear")
            (self.root / self.names[1]).write_bytes(b"after")
            self.assertEqual(pending("--summary")[0]["status"], "review")
            (self.root / self.names[2]).write_bytes(b"external")
            self.assertEqual(pending("--summary"), [
                dict(journal=str(journal), status="manual", version=2,
                     unchanged=2, restorable=1, manual=1)])
            data = json.loads(journal.read_bytes())
            data["entries"][0]["before"] = "corrupt"
            journal.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(pending("--summary"), [dict(journal=str(journal), status="unavailable")])
            data["root"] = "other"
            journal.write_text(json.dumps(data), encoding="utf-8")
            self.assertFalse(pending("--summary"))
            self.assertEqual(self.contents(), ["before", "after", "external", "before", "before"])
