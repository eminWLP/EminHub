import tempfile
import unittest

from eminhub.doctor import diagnose


class DoctorTests(unittest.TestCase):
    def test_optional_inference_checks(self):
        class Provider:
            def models(self):
                return ["chat", "embed"]

            def chat(self, model, messages):
                return "ready"

            def embed(self, model, texts):
                return [[0.1, 0.2]]

        report = diagnose(Provider(), chat_model="chat", embedding_model="embed")
        self.assertTrue(report["ok"])
        self.assertIn("embedding_inference", [c["name"] for c in report["checks"]])
        self.assertFalse(diagnose(Provider(), chat_model="missing")["ok"])

    def test_reports_model_and_workspace_conditions(self):
        class Provider:
            def models(self):
                return ["local"]

        with tempfile.TemporaryDirectory() as folder:
            report = diagnose(Provider(), folder)
            self.assertTrue(report["ok"])
            self.assertIn("models", [item["name"] for item in report["checks"]])

    def test_reports_ollama_failure_without_crashing(self):
        class Provider:
            def models(self):
                raise RuntimeError("unavailable")

        report = diagnose(Provider())
        self.assertFalse(report["ok"])
        self.assertEqual(report["checks"][2]["detail"], "unavailable")
        self.assertIn("Start Ollama locally", report["next_steps"][0])
