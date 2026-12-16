from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eminhub.cli import main


class ConfigureCliTests(unittest.TestCase):
    def test_launch_uses_saved_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder) / "profile.json"
            with patch("sys.argv", ["eminhub", "configure", "--profile", str(profile)]), \
                    patch("eminhub.cli.Ollama") as provider:
                provider.return_value.models.return_value = ["local:latest"]
                main()
            with patch("sys.argv", ["eminhub", "launch", "--profile", str(profile)]), \
                    patch("eminhub.cli.Ollama"), patch("eminhub.gui.launch") as launch:
                main()
            self.assertEqual(launch.call_args.args[1], "local:latest")
            self.assertTrue(launch.call_args.args[9])
            self.assertEqual(launch.call_args.args[10], "tr")

    def test_launch_without_profile_does_not_create_data(self):
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder) / "missing.json"
            with patch("sys.argv", ["eminhub", "launch"]), \
                    patch("eminhub.cli.default_profile", return_value=profile), \
                    patch("eminhub.cli.Ollama"), patch("eminhub.gui.launch") as launch:
                main()
            self.assertFalse(profile.exists())
            self.assertTrue(launch.call_args.args[9])
