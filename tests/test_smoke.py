import json
import unittest

from eminhub.smoke import live_smoke


class FakeProvider:
    def models(self):
        return ["local"]

    def chat(self, model, messages):
        return "Hello"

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
