import json
from pathlib import Path
import tempfile
import unittest

from eminhub.assistant import ResearchAssistant, Step, parse_plan, source_labels, bound_result
from eminhub.memory import Memory
from eminhub.workspace import Workspace


class FakeProvider:
    def __init__(self, plan):
        self.plan_result = plan
        self.calls = []

    def chat(self, model, messages):
        self.calls.append(messages)
        return self.plan_result if len(self.calls) == 1 else "Local answer"


class AssistantTests(unittest.TestCase):
    def test_source_warnings(self):
        from eminhub.assistant import evidence_summary
        self.assertIn("unverified", evidence_summary([]))
        summary = evidence_summary([{"tool": "search_files", "result": '[{"path":"a.txt","line":3}]',
                                     "truncated": True}])
        self.assertIn("a.txt:3", summary)
        self.assertIn("truncated", summary)

    def test_truncated_evidence_retains_source_identifiers(self):
        value = json.dumps([{"id": 4, "content": "x" * 10000}])
        bounded, truncated = bound_result(value, 100)
        self.assertTrue(truncated)
        self.assertLessEqual(len(bounded), 100)
        self.assertEqual(source_labels([{"tool": "recall_notes", "argument": "x",
                                         "result": bounded}]), ["note: 4"])

    def test_reviewed_research_uses_workspace_and_notes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "guide.txt").write_text("Build with Python", encoding="utf-8")
            store = Memory(root / "notes.sqlite3")
            store.add("Python setup note")
            plan = json.dumps({"steps": [
                {"tool": "read_file", "argument": "guide.txt"},
                {"tool": "recall_notes", "argument": "Python"},
            ]})
            provider = FakeProvider(plan)
            assistant = ResearchAssistant(provider, "local", Workspace(root), store)
            steps = assistant.plan("How to build?")
            with self.assertRaises(PermissionError):
                assistant.answer("How to build?", steps)
            self.assertEqual(len(provider.calls), 1)
            answer, evidence = assistant.answer("How to build?", steps, approved=True)
            self.assertEqual(answer, "Local answer")
            self.assertIn("Build with Python", evidence[0]["result"])
            self.assertIn("Python setup note", evidence[1]["result"])
            self.assertEqual(source_labels(evidence), ["file: guide.txt", "note: 1"])

    def test_rejects_invalid_or_unsafe_plan(self):
        for raw in ('{"steps":[{"tool":"execute","argument":"cmd"}]}',
                    '{"steps":[{"tool":"read_file","argument":"a"}],"extra":1}',
                    '{"steps":[1]}'):
            with self.assertRaises(ValueError):
                parse_plan(raw)
        with tempfile.TemporaryDirectory() as folder:
            provider = FakeProvider('{"steps":[{"tool":"read_file","argument":"../secret"}]}')
            assistant = ResearchAssistant(provider, "local", Workspace(folder))
            with self.assertRaises(ValueError):
                assistant.plan("read secret")
            with self.assertRaises(ValueError):
                assistant.answer("question", [Step("execute", "oops")], approved=True)

    def test_semantic_source_requires_approval(self):
        class Index:
            def query(self, text, limit):
                return [{"path": "guide.txt", "text": "answer"}]

        provider = FakeProvider('{"steps":[{"tool":"search_index","argument":"question"}]}')
        assistant = ResearchAssistant(provider, "local", semantic=Index())
        steps = assistant.plan("question")
        answer, evidence = assistant.answer("question", steps, approved=True)
        self.assertEqual(answer, "Local answer")
        self.assertIn("guide.txt", evidence[0]["result"])

    def test_structured_plan_is_used_when_provider_supports_it(self):
        class StructuredProvider(FakeProvider):
            schema = None

            def structured_chat(self, model, messages, schema):
                self.schema = schema
                return '{"steps":[]}'

        provider = StructuredProvider("unused")
        assistant = ResearchAssistant(provider, "local")
        self.assertEqual(assistant.plan("question"), [])
        self.assertIn("steps", provider.schema["properties"])
