"""Local lexical ranking for explicit notes."""
from collections import Counter
import math
import re
import unicodedata


def fold_text(text):
    """Normalize case for Turkish and other Unicode search input."""
    if text.isascii():
        return text.lower()
    return unicodedata.normalize("NFKC", text).casefold().replace("\u0307", "").replace("ı", "i")


def tokens(text):
    return re.findall(r"[^\W_]+", fold_text(text), flags=re.UNICODE)


def rank_notes(query, notes, limit=5, *, distinct_paths=False):
    """Rank candidate notes with BM25; ties favor newer note IDs."""
    if not isinstance(query, str) or len(query) > 4096:
        raise ValueError("Query must be text up to 4096 characters")
    terms = set(tokens(query))
    if not terms:
        return []
    documents = [(note, Counter(tokens(note["content"]))) for note in notes]
    if not documents:
        return []
    average = sum(sum(counts.values()) for _, counts in documents) / len(documents) or 1
    frequency = {term: sum(term in counts for _, counts in documents) for term in terms}
    scored = []
    for note, counts in documents:
        length = sum(counts.values())
        score = 0.0
        for term in terms:
            count = counts[term]
            if count:
                inverse = math.log(1 + (len(documents) - frequency[term] + 0.5) / (frequency[term] + 0.5))
                score += inverse * count * 2.2 / (count + 1.2 * (0.25 + 0.75 * length / average))
        if score > 0:
            scored.append((score, note["id"], note))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    limit = max(1, min(int(limit), 20))
    results, seen = [], set()
    for _, _, note in scored:
        if distinct_paths:
            if note["path"] in seen:
                continue
            seen.add(note["path"])
        results.append(note)
        if len(results) == limit:
            break
    return results
