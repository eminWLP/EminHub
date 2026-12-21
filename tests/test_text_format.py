import unittest
import tempfile
from eminhub.workspace import Workspace
from eminhub.text_format import editor_text, restore_format


class TextFormatTests(unittest.TestCase):
    def test_preview_cr_endings(self):
        with tempfile.TemporaryDirectory() as folder:
            ws = Workspace(folder)
            (ws.root / "a.txt").write_bytes(b"first\rsecond\r")
            for end in ("\r", "\n", "\r\n", ""):
                diff = ws.propose("a.txt", "first\rnext" + end).diff
                self.assertEqual(diff.count("No newline"), int(not end))

    def test_preserves_bom_and_mixed_endings(self):
        original = "\ufefffirst\r\nsecond\nthird\r\nlast"
        shown = editor_text(original)
        self.assertEqual(shown, "first\nsecond\nthird\nlast")
        self.assertEqual(restore_format(original, shown), original)
        self.assertEqual(restore_format(original, shown.replace("second", "changed")),
                         "\ufefffirst\r\nchanged\nthird\r\nlast")

    def test_final_newline_and_new_files(self):
        self.assertEqual(restore_format("a\r\nb", "a\nb\n"), "a\r\nb\r\n")
        self.assertEqual(restore_format("a\r\n", "a"), "a")
        self.assertEqual(restore_format("", "new\n"), "new\n")
        self.assertEqual(restore_format("", ""), "")
