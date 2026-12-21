from pathlib import Path
import tempfile
import unittest

from eminhub.memory import Memory
from eminhub.retrieval import rank_notes


class RetrievalTests(unittest.TestCase):
    def test_ranking_probe_validates_order_and_limits(self):
        import tracemalloc
        from unittest.mock import patch
        from scripts.arsiv.benchmark_workspace import measure_ranking
        for value in (4, 10001, True):
            with self.assertRaises(ValueError):
                measure_ranking(value)
        if tracemalloc.is_tracing():
            with self.assertRaises(RuntimeError):
                measure_ranking(5)
            return
        result = measure_ranking(5)
        self.assertGreater(result["peak_python_bytes"], 0)
        self.assertEqual(result["top_ids"], [4, 3, 2, 1, 0])
        with patch("scripts.arsiv.benchmark_workspace.rank_notes", return_value=[]):
            with self.assertRaisesRegex(ValueError, "order"):
                measure_ranking(5)
        self.assertFalse(tracemalloc.is_tracing())

    def test_full_corpus_length_and_term_order(self):
        notes = [{"id": 1, "content": "x"}, {"id": 2, "content": "x x y y y y"}]
        self.assertEqual(rank_notes("x", iter(notes))[0]["id"], 1)
        notes.append({"id": 3, "content": "unrelated " * 100})
        self.assertEqual(rank_notes("x", iter(notes))[0]["id"], 2)
        tied = [{"id": 1, "content": "a b c"}, {"id": 2, "content": "c b a"}]
        self.assertEqual(rank_notes("b c a", tied), tied[::-1])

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
