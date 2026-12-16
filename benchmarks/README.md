# Retrieval benchmark

35 queries cover Turkish and English text, duplicate filenames, long documents
and three unanswerable queries. Empty expected lists count toward false hits
and are excluded from recall and reciprocal rank. Use limit 5 for release
checks. Compare median and nearest-rank p95 in milliseconds on the same PC.

These synthetic Turkish cases cover direct terms and paraphrases. They are
small regression fixtures, and cannot establish quality on personal documents.

```powershell
eminhub evaluate --root benchmarks/workspace --cases benchmarks/cases.json --limit 3
```

Build an index outside the workspace, then add `--index-db PATH --model MODEL
--compare` to measure text and hybrid retrieval on the same cases. Evaluate
with representative private cases before choosing a retrieval method.
