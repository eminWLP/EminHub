import tempfile
import unittest
from unittest.mock import patch

from eminhub.doctor import diagnose, format_report
from eminhub.locale import translator


class DoctorTests(unittest.TestCase):
    def test_report_formats_model_lists_and_next_steps(self):
        report = {"checks": [{"name": "models", "ok": True, "detail": ["one", "two"]},
                             {"name": "ollama", "ok": False, "detail": "offline"}],
                  "next_steps": ["Start Ollama locally, then run ollama list."]}
        rendered = format_report(report)
        self.assertIn("[OK] models · one, two", rendered)
        self.assertIn("[!] ollama · offline", rendered)
        self.assertIn("Next steps", rendered)
        localized = format_report(report, translator("tr"))
        self.assertIn("Modeller", localized)
        self.assertIn("Sonraki adımlar", localized)
        self.assertIn("Ollama'yı başlat", localized)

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

    def test_inference_accepts_implicit_latest_tag(self):
        class Provider:
            def models(self):
                return ["chat:latest"]

            def chat(self, model, messages):
                return "ready"

        self.assertTrue(diagnose(Provider(), chat_model="chat")["ok"])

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

class PrivacyPreviewTests(unittest.TestCase):
    def test_private_preview_excludes_untrusted_details(self):
        import json
        from eminhub.doctor import private_preview
        secret = "C:/Users/private-user/secret prompt TOKEN=abc"
        report = {"checks": [{"name": "workspace", "ok": True, "detail": secret},
                             {"name": secret, "ok": False, "detail": secret}],
                  "next_steps": [secret]}
        preview = private_preview(report)
        self.assertNotIn(secret, json.dumps(preview))
        self.assertEqual(preview["checks"], [{"name": "workspace", "ok": True}])
