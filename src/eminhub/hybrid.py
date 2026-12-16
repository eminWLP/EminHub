"""Combine ranked text matches and semantic matches locally."""
from .knowledge import ranked_search


def hybrid_search(workspace, index, query, limit=10):
    limit = max(1, min(int(limit), 20))
    lexical = ranked_search(workspace, query, 20)
    semantic = index.query(query, 20)
    merged = {}
    for name, rows in (("text", lexical), ("semantic", semantic)):
        for position, row in enumerate(rows, 1):
            key = (row["path"], row["line"])
            item = merged.setdefault(key, {"path": key[0], "line": key[1],
                                           "text": row["text"][:500], "score": 0.0, "sources": []})
            item["score"] += 1 / (60 + position)
            if name not in item["sources"]:
                item["sources"].append(name)
    results = sorted(merged.values(), key=lambda row: (-row["score"], row["path"], row["line"]))
    for row in results:
        row["score"] = round(row["score"], 6)
    return results[:limit]
