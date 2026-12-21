# Retrieval benchmark

Run `python scripts/arsiv/benchmark_workspace.py --ranking 1500` with `src` on
PYTHONPATH for a reproducible BM25 allocation probe. The fixture uses
161 words per document and checks the five winning IDs for equal scores.
The peak covers traced Python allocations during ranking only. It excludes
input preparation, file scanning, the desktop application and model memory.

Check `incomplete_lexical_scans` before interpreting scores. Each case
includes scan counts and limits. A top-k cutoff alone is expected, while
skipped files or candidate, input byte or entry limits can affect recall.
This counter covers the lexical component of both modes.

The separate `cases-validation-v2.json` and `validation_workspace` contain
50 answerable and 10 unanswerable synthetic queries. Keep them out of tuning.
The split checker detects normalized duplicates and flags high token overlap
for manual review. It cannot establish semantic independence.
The validation cases also label source lines. Evaluation reports
`mean_line_recall` for annotated cases.

```powershell
python scripts/check_benchmark_splits.py benchmarks/cases-expanded.json benchmarks/cases-holdout.json benchmarks/cases-validation-v2.json
eminhub evaluate --root benchmarks/validation_workspace --cases benchmarks/cases-validation-v2.json --limit 5
```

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

The expanded synthetic set contains 75 tuning cases and 25 held-out cases.
Use `cases-expanded.json` for development and reserve `cases-holdout.json`
for final evaluation. Both use the same workspace. Expected documents are
checked for existence before evaluation. The cases include paraphrases and
unanswerable queries, but do not represent private documents.
