import tempfile
import unittest
from unittest.mock import patch

from eminhub.doctor import diagnose


class DoctorTests(unittest.TestCase):
    def test_desktop_failure_is_reported(self):
        class Provider:
            def models(self):
                return ["local"]

        with patch("tkinter.Tk", side_effect=RuntimeError("no display")):
            report = diagnose(Provider(), desktop=True)
        self.assertFalse(report["ok"])
        self.assertEqual(next(c for c in report["checks"] if c["name"] == "desktop")["detail"], "no display")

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
