"""Evaluate workspace retrieval against user supplied expected paths."""
import json
import math
from statistics import median
from time import perf_counter
from pathlib import Path

from .knowledge import search_status, shared_path
from .hybrid import hybrid_status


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
        if (not isinstance(case, dict) or not {"query", "expected"} <= set(case)
                or set(case) - {"query", "expected", "expected_lines"}
                or not isinstance(case["query"], str) or not 0 < len(case["query"].strip()) <= 4096
                or not isinstance(case["expected"], list)
                or any(not isinstance(p, str) for p in case["expected"])):
            raise ValueError("Invalid evaluation case")
        expected = {str(shared_path(workspace, path).relative_to(workspace.root)) for path in case["expected"]}
        if any(not workspace.path(path).is_file() for path in expected):
            raise ValueError("Expected evaluation document does not exist")
        ranges = case.get("expected_lines", {})
        if not isinstance(ranges, dict):
            raise ValueError("Invalid expected line ranges")
        normalized = {}
        for path, interval in ranges.items():
            relative = str(shared_path(workspace, path).relative_to(workspace.root))
            if (relative not in expected or not isinstance(interval, list) or len(interval) != 2
                    or any(type(n) is not int for n in interval) or not 1 <= interval[0] <= interval[1]):
                raise ValueError("Invalid expected line range")
            normalized[relative] = interval
        prepared.append((case["query"], expected, normalized))
    results = []
    for query, expected, ranges in prepared:
        start = perf_counter()
        if index is not None:
            result = hybrid_status(workspace, index, query, 20, distinct_paths=True)
            rows, coverage = result["rows"], result["lexical"]
        else:
            coverage = search_status(workspace, query, 20, ranked=True, distinct_paths=True)
            rows = coverage.pop("rows")
        # Taking the top results is intentional. Missing candidates are a separate issue.
        partial = bool(coverage["skipped"] or set(coverage["limits"]) - {"results"})
        paths = list(dict.fromkeys(row["path"] for row in rows))[:limit]
        elapsed = (perf_counter() - start) * 1000
        hits = expected.intersection(paths)
        first = next((i for i, path in enumerate(paths, 1) if path in expected), None)
        line_hits = set()
        for row in rows:
            if row["path"] not in paths or row["path"] not in ranges or type(row.get("line")) is not int:
                continue
            start_line, end_line = ranges[row["path"]]
            if start_line <= row["line"] <= end_line:
                line_hits.add(row["path"])
        results.append({"query": query, "paths": paths, "latency_ms": round(elapsed, 3),
                        "lexical_scan_incomplete": partial, "lexical": coverage,
                        "line_recall": len(line_hits) / len(ranges) if ranges else None,
                        "recall": len(hits) / len(expected) if expected else None,
                        "reciprocal_rank": (1 / first if first else 0) if expected else None})
    scored = [r for r in results if r["recall"] is not None]
    empty = [r for r in results if r["recall"] is None]
    times = sorted(r["latency_ms"] for r in results)
    line_scores = [r["line_recall"] for r in results if r["line_recall"] is not None]
    return {"mode": "hybrid" if index is not None else "text", "limit": limit, "cases": results,
            "incomplete_lexical_scans": sum(r["lexical_scan_incomplete"] for r in results),
            "median_ms": median(times), "p95_ms": times[math.ceil(len(times) * .95) - 1],
            "no_result_count": sum(not r["paths"] for r in results),
            "unanswerable": len(empty), "false_hits": sum(bool(r["paths"]) for r in empty),
            "mean_line_recall": sum(line_scores) / len(line_scores) if line_scores else None,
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
        for key in ("mean_recall", "mean_reciprocal_rank", "mean_line_recall", "median_ms", "p95_ms", "false_hits")}}
