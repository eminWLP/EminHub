import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from eminhub.adapters import adapter_snapshot, build_adapters, skill_metadata
from eminhub.assets import verify_assets

REPO = Path(__file__).resolve().parents[1]


class PortableToolsTests(unittest.TestCase):
    def test_model_benchmark_is_sequential_and_excludes_text(self):
        from eminhub.bench_runtime import measure
        class Provider:
            calls = 0
            def require_local_model(self, model):
                return model, {}
            def chat_stream(self, model, messages, callback):
                self.calls += 1
                callback("private answer")
                return "private answer"
        provider = Provider()
        report = measure(provider, "local", "private prompt", 5, lambda: None)
        self.assertEqual(provider.calls, 5)
        self.assertNotIn("private", json.dumps(report))
        self.assertEqual(len(report["subsequent"]), 4)

    def test_benchmark_visible_latency_excludes_initial_whitespace(self):
        from unittest.mock import patch
        from eminhub.bench_runtime import measure

        class Provider:
            def require_local_model(self, model):
                return model, {}

            def chat_stream(self, model, messages, callback, *, think):
                if think is not False:
                    raise AssertionError("Expected explicit opt-out")
                callback(" ")
                callback("hello")
                return " hello"

        with patch("eminhub.bench_runtime.perf_counter", side_effect=[0, 9, 10, 11, 12, 14, 15, 17, 19]):
            report = measure(Provider(), "local", "test", 3, lambda: None, think=False)
        self.assertIs(report["requested_think"], False)
        self.assertEqual(report["first_observed"]["first_text_ms"], 9000)
        self.assertEqual(report["subsequent_first_text_median_ms"], 1500)
        self.assertEqual(report["subsequent_first_text_p95_ms"], 2000)
        self.assertEqual(report["subsequent_median_ms"], 3500)
        for value in (0, "false", []):
            with self.assertRaises(ValueError):
                measure(Provider(), "local", "test", think=value)

    def test_adapters_reference_canonical_skills_and_never_overwrite(self):
        files = adapter_snapshot(REPO)
        self.assertIn(b"skills/development/SKILL.md", files[".agents/skills/development/SKILL.md"])
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "generated"
            build_adapters(REPO, output, True)
            with self.assertRaises(FileExistsError):
                build_adapters(REPO, output, True)
            self.assertTrue((output / ".agents/skills/development/SKILL.md").is_file())
        with self.assertRaises(ValueError):
            skill_metadata("---\nname: wrong\ndescription: test\n---\n", "development")

    def test_asset_hash_missing_and_traversal(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = root / "assets/files"
            files.mkdir(parents=True)
            content = b"sample media"
            (files / "clip.mp4").write_bytes(content)
            entry = {"id": "clip", "filename": "clip.mp4", "sha256": hashlib.sha256(content).hexdigest()}
            manifest = root / "assets/manifest.json"
            manifest.write_text(json.dumps([entry]), encoding="utf-8")
            self.assertTrue(verify_assets(root)["ok"])
            (files / "clip.mp4").write_bytes(b"changed")
            self.assertFalse(verify_assets(root)["ok"])
            (files / "clip.mp4").unlink()
            self.assertEqual(verify_assets(root)["assets"][0]["status"], "missing")
            entry["filename"] = "../secret"
            manifest.write_text(json.dumps([entry]), encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_assets(root)
