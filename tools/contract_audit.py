"""Run the same contract audit as the EminHub CLI."""
import argparse
import json
from pathlib import Path
import sys

source = Path(__file__).resolve().parents[1] / "src"
if source.is_dir():
    sys.path.insert(0, str(source))
from eminhub.clone import audit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    report = audit(args.root)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
