from pathlib import Path
import tempfile
import unittest

from eminhub.knowledge import search, ranked_search
from eminhub.memory import Memory
from eminhub.routing import Router
from eminhub.retrieval import fold_text
from eminhub.workspace import Workspace


class TurkishSearchTests(unittest.TestCase):
    def test_ascii_fast_path_preserves_normalization(self):
        import unicodedata
        text = "".join(chr(n) for n in range(128))
        self.assertEqual(fold_text(text), unicodedata.normalize("NFKC", text).casefold())

    def test_turkish_case_variants(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "workspace"
            root.mkdir()
            (root / "guide.txt").write_text("\u0130STANBUL ara\u015ft\u0131rma", encoding="utf-8")
            workspace = Workspace(root)
            self.assertEqual(search(workspace, "istanbul")[0]["path"], "guide.txt")
            self.assertEqual(ranked_search(workspace, "ARA\u015eTIRMA")[0]["path"], "guide.txt")
            notes = Memory(Path(folder) / "notes.sqlite3")
            notes.add("\u0130STANBUL")
            self.assertEqual(len(notes.search("istanbul")), 1)
            router = Router({"general": "general", "research": "research"})
            self.assertEqual(router.select("ARA\u015eTIRMA", ["general", "research"]).model, "research")
