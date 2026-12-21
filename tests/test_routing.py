import json
from pathlib import Path
import tempfile
import unittest

from eminhub.routing import Router


class RoutingTests(unittest.TestCase):
    def test_selects_installed_specialist(self):
        router = Router({"general": "base", "code": "coder", "research": "reader"})
        self.assertEqual(router.select("Python kod yaz", ["base", "coder"]).model, "coder")
        self.assertEqual(router.select("Kaynak araştır", ["base", "reader"]).model, "reader")

    def test_falls_back_or_reports_missing_model(self):
        router = Router({"general": "base", "code": "coder"})
        self.assertEqual(router.select("debug", ["base"]).model, "base")
        with self.assertRaises(ValueError):
            router.select("debug", [])

    def test_resolves_implicit_latest_tag(self):
        router = Router({"general": "base", "code": "coder"})
        self.assertEqual(router.select("debug", ["base:latest", "coder:latest"]).model, "coder:latest")

    def test_configuration_validation(self):
        for config in ({}, {"general": ""}, {"general": "base", "unknown": "x"}, []):
            with self.assertRaises(ValueError):
                Router(config)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "routes.json"
            path.write_text(json.dumps({"general": "base"}), encoding="utf-8")
            self.assertEqual(Router.load(path).select("hello", ["base"]).category, "general")

    def test_embedded_substrings_do_not_trigger_specialists(self):
        router = Router({"general": "base", "code": "coder", "research": "reader"})
        for message in ("Barkod nasıl okunur?", "Unicode nedir?", "Kaynakçı maaşı", "resources"):
            with self.subTest(message=message):
                self.assertEqual(router.select(message, ["base", "coder", "reader"]).model, "base")

    def test_inflections_and_punctuation(self):
        router = Router({"general": "base", "code": "coder", "research": "reader"})
        for message, category in (("KODUMU düzelt", "code"), ("hata: ayıkla", "code"),
                                  ("debugging", "code"), ("python3", "code"),
                                  ("Kaynakları bul", "research"), ("ARAŞTIRMA yap", "research"),
                                  ("karşılaştırabilir misin", "research")):
            with self.subTest(message=message):
                self.assertEqual(router.select(message, ["base", "coder", "reader"]).category, category)
