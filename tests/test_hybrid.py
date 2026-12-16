from pathlib import Path
import tempfile
import unittest

from eminhub.hybrid import hybrid_search
from eminhub.workspace import Workspace
from eminhub.assistant import ResearchAssistant, Step, source_labels


class HybridTests(unittest.TestCase):
    def test_combines_matching_sources(self):
        class Index:
            def query(self, query, limit):
                return [{"path": "guide.txt", "line": 1, "text": "python guide"},
                        {"path": "other.txt", "line": 1, "text": "related"}]

        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "guide.txt").write_text("python guide", encoding="utf-8")
            results = hybrid_search(Workspace(folder), Index(), "python")
            self.assertEqual(results[0]["sources"], ["text", "semantic"])
            self.assertEqual(results[1]["sources"], ["semantic"])
            class Provider:
                def chat(self, model, messages):
                    return "answer"

            assistant = ResearchAssistant(Provider(), "local", Workspace(folder), semantic=Index())
            answer, evidence = assistant.answer("python", [Step("search_hybrid", "python")], approved=True)
            self.assertEqual(answer, "answer")
            self.assertIn("file: guide.txt", source_labels(evidence))
