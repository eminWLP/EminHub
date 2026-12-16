from pathlib import Path
import tempfile
import unittest

from eminhub.suggest import suggest
from eminhub.workspace import Workspace


class Provider:
    def __init__(self, output, change=None):
        self.output = output
        self.change = change

    def chat(self, model, messages):
        if self.change:
            self.change()
        return self.output


class SuggestTests(unittest.TestCase):
    def test_proposal_requires_explicit_apply(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "note.txt"
            path.write_text("old", encoding="utf-8")
            workspace = Workspace(folder)
            proposal = suggest(workspace, Provider("new"), "local", "note.txt", "update")
            self.assertIn("+new", proposal.diff)
            self.assertEqual(path.read_text(encoding="utf-8"), "old")
            with self.assertRaises(PermissionError):
                workspace.apply(proposal)
            workspace.apply(proposal, approved=True)
            self.assertEqual(path.read_text(encoding="utf-8"), "new")

    def test_source_change_during_generation_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "note.txt"
            path.write_text("old", encoding="utf-8")
            provider = Provider("new", lambda: path.write_text("changed", encoding="utf-8"))
            with self.assertRaises(ValueError):
                suggest(Workspace(folder), provider, "local", "note.txt", "update")
