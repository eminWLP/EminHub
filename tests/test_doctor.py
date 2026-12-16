import tempfile
import unittest

from eminhub.doctor import diagnose


class DoctorTests(unittest.TestCase):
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
