"""Evaluate workspace retrieval against user supplied expected paths."""
import json
import math
from statistics import median
from time import perf_counter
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
                or not isinstance(case["expected"], list)
                or any(not isinstance(p, str) for p in case["expected"])):
            raise ValueError("Invalid evaluation case")
        expected = {str(workspace.path(path).relative_to(workspace.root)) for path in case["expected"]}
        prepared.append((case["query"], expected))
    results = []
    for query, expected in prepared:
        start = perf_counter()
        rows = (hybrid_search(workspace, index, query, 20, distinct_paths=True) if index
                else ranked_search(workspace, query, 20, distinct_paths=True))
        paths = list(dict.fromkeys(row["path"] for row in rows))[:limit]
        elapsed = (perf_counter() - start) * 1000
        hits = expected.intersection(paths)
        first = next((i for i, path in enumerate(paths, 1) if path in expected), None)
        results.append({"query": query, "paths": paths, "latency_ms": round(elapsed, 3),
                        "recall": len(hits) / len(expected) if expected else None,
                        "reciprocal_rank": (1 / first if first else 0) if expected else None})
    scored = [r for r in results if r["recall"] is not None]
    empty = [r for r in results if r["recall"] is None]
    times = sorted(r["latency_ms"] for r in results)
    return {"mode": "hybrid" if index else "text", "limit": limit, "cases": results,
            "median_ms": median(times), "p95_ms": times[math.ceil(len(times) * .95) - 1],
            "no_result_count": sum(not r["paths"] for r in results),
            "unanswerable": len(empty), "false_hits": sum(bool(r["paths"]) for r in empty),
            **{"mean_" + key: sum(r[key] for r in scored) / len(scored) if scored else None
               for key in ("recall", "reciprocal_rank")}}


def compare(workspace, cases_file, index, limit=5):
    """Measure both retrieval methods against the same labeled cases."""
    if index is None:
        raise ValueError("Comparison requires a semantic index")
    text = evaluate(workspace, cases_file, limit)
    hybrid = evaluate(workspace, cases_file, limit, index)
    return {"text": text, "hybrid": hybrid, "delta": {
        key: hybrid[key] - text[key] if text[key] is not None else None
        for key in ("mean_recall", "mean_reciprocal_rank", "median_ms", "p95_ms", "false_hits")}}
