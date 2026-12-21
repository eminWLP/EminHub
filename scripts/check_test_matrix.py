"""Detect stale or duplicated rows without changing the manual review decisions."""
import csv
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield ("tests/" + type(item).__module__.replace(".", "/") + ".py",
                   type(item).__name__, item.id().split(".")[-1])


def verify():
    sys.path[:0] = [str(ROOT), str(ROOT / "src")]
    loader = unittest.TestLoader()
    actual = Counter(cases(loader.discover(str(ROOT / "tests"))))
    if loader.errors:
        raise RuntimeError("\n".join(loader.errors))
    with (ROOT / "docs/RUST_TEST_MATRIX.csv").open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    recorded = Counter((r["Python"], r["Class"], r["Test"]) for r in rows)
    issues = []
    for key in sorted(recorded.keys() | actual.keys()):
        if recorded[key] != 1 or actual[key] != 1:
            issues.append(f"{key}: {actual[key]} discovered / {recorded[key]} recorded")
    for row in rows:
        if not row["Review"].strip():
            issues.append(f"Missing review status for {row['Test']}")
    if issues:
        raise SystemExit("\n".join(issues))
    print(f"Verified {len(actual)} unique test entries. Behavior equivalence requires review.")


if __name__ == "__main__":
    verify()
