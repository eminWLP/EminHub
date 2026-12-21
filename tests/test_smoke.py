import json
import unittest

from eminhub.smoke import live_smoke


class FakeProvider:
    def models(self):
        return ["local"]

    def chat(self, model, messages):
        return "Blue."

    def chat_stream(self, model, messages, callback):
        callback("Hello")
        return "Hello"

    def structured_chat(self, model, messages, schema):
        if "steps" in schema["properties"]:
            return json.dumps({"steps": [{"tool": "read_file", "argument": "sample.txt"}]})
        return '{"ready":true}'

    def embed(self, model, texts):
        return [[1.0] for _ in texts]


class SmokeTests(unittest.TestCase):
    def test_full_fake_provider(self):
        report = live_smoke(FakeProvider(), "local", "embed")
        self.assertTrue(report["ok"], report)
        self.assertEqual(len(report["checks"]), 6)

    def test_missing_model_stops_checks(self):
        report = live_smoke(FakeProvider(), "missing")
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["checks"]), 1)

    def test_false_positive_responses_are_rejected(self):
        class Incorrect(FakeProvider):
            def structured_chat(self, model, messages, schema):
                return '{"steps":[]}' if "steps" in schema["properties"] else '{"ready":false}'

            def embed(self, model, texts):
                return []

        report = live_smoke(Incorrect(), "local", "embed")
        failures = {item["name"] for item in report["checks"] if not item["ok"]}
        self.assertFalse(report["ok"])
        self.assertEqual(failures, {"structured", "research_and_workspace", "embedding"})

    def test_correct_evidence_with_wrong_answer_fails(self):
        class WrongColor(FakeProvider):
            def chat(self, model, messages):
                return "Green"

        report = live_smoke(WrongColor(), "local")
        self.assertFalse(report["ok"])
        self.assertIn("color", report["checks"][-1]["error"])
