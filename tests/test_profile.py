import argparse
import json
from pathlib import Path
import tempfile
import unittest

from eminhub.profile import apply_profile, configure_profile, default_profile, load_profile, save_profile
from unittest.mock import patch


class ProfileTests(unittest.TestCase):
    def test_profile_resolves_latest_without_selecting_first_model(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            configure_profile(path, "chat", ["other", "chat:latest"])
            self.assertEqual(load_profile(path)["model"], "chat:latest")

    def test_configure_validates_model_and_preserves_existing_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings" / "profile.json"
            with self.assertRaises(ValueError):
                configure_profile(path, "missing", ["local"])
            self.assertFalse(path.parent.exists())
            configure_profile(path, None, ["local"], notes=True, session=True)
            settings = load_profile(path)
            self.assertEqual(settings["model"], "local")
            self.assertEqual(Path(settings["memory_db"]).resolve(), (path.parent / "notes.sqlite3").resolve())
            self.assertEqual(Path(settings["session"]).resolve(), (path.parent / "chat.json").resolve())
            with self.assertRaises(FileExistsError):
                configure_profile(path, "other", ["other"])
            self.assertEqual(load_profile(path)["model"], "local")
            configure_profile(path, "other", ["other"], overwrite=True)
            self.assertEqual(load_profile(path)["model"], "other")

    def test_ambiguous_model_requires_selection_and_default_path_is_read_only(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", {"LOCALAPPDATA": folder}):
            path = default_profile()
            self.assertEqual(path, Path(folder) / "EminHub" / "profile.json")
            with self.assertRaises(ValueError):
                configure_profile(path, None, ["a", "b"])
            self.assertFalse(path.parent.exists())

    def test_save_profile_validates_before_replacing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            save_profile(path, {"model": "local", "language": "tr", "stream": True})
            self.assertEqual(load_profile(path)["language"], "tr")
            with self.assertRaises(ValueError):
                save_profile(path, {"language": "invalid"})
            self.assertEqual(load_profile(path)["model"], "local")

    def test_explicit_options_win_and_unknown_settings_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            path.write_text(json.dumps({"model": "profile-model", "auto_memory": True}), encoding="utf-8")
            args = argparse.Namespace(profile=str(path), model="chosen", auto_memory=False)
            apply_profile(args)
            self.assertEqual(args.model, "chosen")
            self.assertTrue(args.auto_memory)
            path.write_text('{"unexpected":true}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_profile(path)
