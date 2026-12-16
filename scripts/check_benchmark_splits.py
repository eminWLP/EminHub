"""Check normalized duplicates and flag possible cross-split paraphrases."""
import argparse
import json
from pathlib import Path
import re
import unicodedata


def normalize(text):
    text = text.casefold().replace("ı", "i")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", text))


def check(paths):
    splits = []
    for path in paths:
        cases = json.loads(Path(path).read_text(encoding="utf-8"))
        splits.append([(case["query"], normalize(case["query"])) for case in cases])
    duplicates, candidates = [], []
    for i, left in enumerate(splits):
        for j in range(i + 1, len(splits)):
            for a, na in left:
                for b, nb in splits[j]:
                    if na == nb:
                        duplicates.append([i, j, a, b])
                        continue
                    x, y = set(na.split()), set(nb.split())
                    if x and y and len(x & y) / len(x | y) >= .8:
                        candidates.append([i, j, a, b])
    return {"duplicates": duplicates, "review_candidates": candidates}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("splits", nargs="+")
    args = parser.parse_args()
    report = check(args.splits)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(bool(report["duplicates"]))
