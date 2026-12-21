"""Local lexical ranking for explicit notes."""
from collections import Counter
import math
import re
import unicodedata


def fold_text(text):
    """Normalize case for Turkish and other Unicode search input."""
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
    # Nonmatching words still contribute to BM25 length normalization.
    # Only retain the counts that can affect a query term's score.
    documents = []
    frequency = Counter()
    total_length = size = 0
    for note in notes:
        words = tokens(note["content"])
        size += 1
        total_length += len(words)
        counts = Counter(word for word in words if word in terms)
        if counts:
            frequency.update(counts.keys())
            documents.append((note, len(words), counts))
    if not documents:
        return []
    average = total_length / size
    weights = {term: math.log(1 + (size - n + 0.5) / (n + 0.5))
               for term, n in frequency.items()}
    scored = []
    for note, length, counts in documents:
        normalization = 1.2 * (0.25 + 0.75 * length / average)
        score = math.fsum(weights[term] * count * 2.2 / (count + normalization)
                          for term, count in counts.items())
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
