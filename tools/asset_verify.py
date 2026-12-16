"""Run with EminHub installed, or with PYTHONPATH=src from the repository root."""
import argparse
import json
import sys
from pathlib import Path

source = Path(__file__).resolve().parents[1] / "src"
if source.is_dir():
    sys.path.insert(0, str(source))
from eminhub.assets import verify_assets


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--media-info", action="store_true")
    args = parser.parse_args()
    parser.add_argument("--strict", action="store_true", help="Require a complete, nonempty asset inventory")
    try:
        report = verify_assets(args.root, args.media_info, strict=args.strict)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
