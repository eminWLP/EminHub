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
