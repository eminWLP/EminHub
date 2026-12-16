"""Evaluate workspace retrieval against user supplied expected paths."""
import json
from pathlib import Path

from .knowledge import ranked_search
from .hybrid import hybrid_search


def evaluate(workspace, cases_file, limit=5, index=None):
    limit = max(1, min(int(limit), 20))
    with Path(cases_file).open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Evaluation cases exceed 64 KiB")
    cases = json.loads(raw)
    if not isinstance(cases, list) or not 1 <= len(cases) <= 100:
        raise ValueError("Provide 1 to 100 evaluation cases")
    prepared = []
    for case in cases:
        if (not isinstance(case, dict) or set(case) != {"query", "expected"}
                or not isinstance(case["query"], str) or not 0 < len(case["query"].strip()) <= 4096
                or not isinstance(case["expected"], list) or not case["expected"]
                or any(not isinstance(p, str) for p in case["expected"])):
            raise ValueError("Invalid evaluation case")
        expected = {str(workspace.path(path).relative_to(workspace.root)) for path in case["expected"]}
        prepared.append((case["query"], expected))
    results = []
    for query, expected in prepared:
        # Measure document retrieval, so multiple matching lines count once.
        rows = (hybrid_search(workspace, index, query, 20) if index
                else ranked_search(workspace, query, 20))
        paths = list(dict.fromkeys(row["path"] for row in rows))[:limit]
        hits = expected.intersection(paths)
        first = next((i for i, path in enumerate(paths, 1) if path in expected), None)
        results.append({"query": query, "paths": paths, "recall": len(hits) / len(expected),
                        "reciprocal_rank": 1 / first if first else 0})
    return {"mode": "hybrid" if index else "text", "limit": limit, "cases": results,
            "mean_recall": sum(r["recall"] for r in results) / len(results),
            "mean_reciprocal_rank": sum(r["reciprocal_rank"] for r in results) / len(results)}


def compare(workspace, cases_file, index, limit=5):
    """Measure both retrieval methods against the same labeled cases."""
    if index is None:
        raise ValueError("Comparison requires a semantic index")
    text = evaluate(workspace, cases_file, limit)
    hybrid = evaluate(workspace, cases_file, limit, index)
    return {"text": text, "hybrid": hybrid, "delta": {
        key: hybrid[key] - text[key] for key in ("mean_recall", "mean_reciprocal_rank")}}
