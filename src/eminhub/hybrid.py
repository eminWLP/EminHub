"""Combine ranked text matches and semantic matches locally."""
from .knowledge import search_status


def hybrid_search(workspace, index, query, limit=10, *, distinct_paths=False):
    return hybrid_status(workspace, index, query, limit, distinct_paths=distinct_paths)["rows"]


def hybrid_status(workspace, index, query, limit=10, *, distinct_paths=False):
    limit = max(1, min(int(limit), 20))
    coverage = search_status(workspace, query, 20, ranked=True, distinct_paths=distinct_paths)
    lexical = coverage.pop("rows")
    semantic = index.query(query, 20, distinct_paths=True) if distinct_paths else index.query(query, 20)
    merged = {}
    for name, rows in (("text", lexical), ("semantic", semantic)):
        for position, row in enumerate(rows, 1):
            key = row["path"] if distinct_paths else (row["path"], row["line"])
            item = merged.setdefault(key, {"path": row["path"], "line": row["line"],
                                           "text": row["text"][:500], "score": 0.0, "sources": []})
            if name not in item["sources"]:
                item["score"] += 1 / (60 + position)
                item["sources"].append(name)
    results = sorted(merged.values(), key=lambda row: (-row["score"], row["path"], row["line"]))
    for row in results:
        row["score"] = round(row["score"], 6)
    return {"rows": results[:limit], "lexical": coverage, "semantic_hits": len(semantic),
            "merged_count": len(results), "results_limited": len(results) > limit}
