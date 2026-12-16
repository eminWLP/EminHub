from pathlib import Path
import tempfile
import unittest

from eminhub.memory import Memory
from eminhub.retrieval import rank_notes


class RetrievalTests(unittest.TestCase):
    def test_ranks_multiple_terms_and_ignores_unrelated_notes(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Memory(Path(folder) / "notes.sqlite3")
            store.add("Python installation")
            best = store.add("Python SQLite migration")
            store.add("Garden watering")
            results = store.retrieve("python sqlite", 2)
            self.assertEqual(results[0]["id"], best)
            self.assertEqual(len(results), 2)
            self.assertEqual(store.retrieve(""), [])

    def test_query_validation_and_ties(self):
        with self.assertRaises(ValueError):
            rank_notes("x" * 4097, [])
        notes = [{"id": 1, "content": "hello"}, {"id": 2, "content": "hello"}]
        self.assertEqual(rank_notes("HELLO", notes)[0]["id"], 2)
