# Retrieval benchmark

These synthetic Turkish cases cover direct terms and paraphrases. They are
small regression fixtures, and cannot establish quality on personal documents.

```powershell
eminhub evaluate --root benchmarks/workspace --cases benchmarks/cases.json --limit 3
```

Build an index outside the workspace, then add `--index-db PATH --model MODEL
--compare` to measure text and hybrid retrieval on the same cases. Evaluate
with representative private cases before choosing a retrieval method.
