"""Build a standard-library-only executable Python archive."""
import argparse
from pathlib import Path
import shutil
import tempfile
import zipapp


def build(destination):
    root = Path(__file__).resolve().parents[1]
    source = root / "src" / "eminhub"
    destination = Path(destination).resolve()
    if destination.is_relative_to(root / "src"):
        raise ValueError("Output must be outside the source directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        package = Path(directory) / "eminhub"
        package.mkdir()
        for path in source.glob("*.py"):
            shutil.copyfile(path, package / path.name)
        zipapp.create_archive(directory, target=destination,
                              main="eminhub.cli:main", compressed=True)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="dist/eminhub.pyz")
    args = parser.parse_args()
    print(build(args.output))
