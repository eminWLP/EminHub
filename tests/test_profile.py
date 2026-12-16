import argparse
import json
from pathlib import Path
import tempfile
import unittest

from eminhub.profile import apply_profile, load_profile


class ProfileTests(unittest.TestCase):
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
