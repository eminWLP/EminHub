import unittest

from eminhub.context import with_relevant_notes


class Store:
    def __init__(self):
        self.calls = 0

    def retrieve(self, message, limit):
        self.calls += 1
        return [{"id": 3, "content": "relevant " * 3000}]


class AutoContextTests(unittest.TestCase):
    def test_relevant_notes_are_bounded_and_manual_context_wins(self):
        store = Store()
        result = with_relevant_notes(store, "question", {"name": "a.txt", "content": "file"})
        self.assertEqual(result["name"], "a.txt")
        self.assertEqual(len(result["notes"][0]["content"]), 2000)
        manual = {"notes": [{"id": 1, "content": "chosen"}]}
        self.assertEqual(with_relevant_notes(store, "question", manual), manual)
        self.assertEqual(store.calls, 1)
