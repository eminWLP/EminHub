from pathlib import Path
import tomllib
import unittest

from eminhub import __version__


class MetadataTests(unittest.TestCase):
    def test_package_version_matches_project_metadata(self):
        root = Path(__file__).resolve().parents[1]
        with (root / "pyproject.toml").open("rb") as stream:
            project = tomllib.load(stream)["project"]
        self.assertEqual(project["version"], __version__)
