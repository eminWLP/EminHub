"""Build a standard-library-only executable Python archive."""
import argparse
from pathlib import Path
import zipfile


def write_entry(archive, name, data):
    """Use stable metadata so identical sources produce identical archives."""
    info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def build(destination):
    root = Path(__file__).resolve().parents[1]
    source = root / "src" / "eminhub"
    destination = Path(destination).resolve()
    if destination.is_relative_to(root / "src"):
        raise ValueError("Output must be outside the source directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w") as archive:
        write_entry(archive, "__main__.py", b"from eminhub.cli import main\nmain()\n")
        for path in sorted(source.glob("*.py")):
            write_entry(archive, "eminhub/" + path.name, path.read_bytes())
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="dist/eminhub.pyz")
    args = parser.parse_args()
    print(build(args.output))
