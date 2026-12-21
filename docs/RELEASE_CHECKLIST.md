# Release verification

For 1.0.0, build and verify the bundle with
`python scripts/build_bundle.py` and
`python scripts/verify_bundle.py dist/eminhub-windows.zip --version 1.0.0`.
Record the printed SHA-256 alongside the source commit. Checksums detect
changes but do not authenticate the publisher.

Before updating, export notes and sessions to a separate folder and retain
the previous bundle. If an update fails, the installer attempts to restore
application files. If restoration fails, keep the reported staging folder
and restore from its previous files. Profiles and user data remain separate
from the application installation.

## Automated checks

1. Run `python -m unittest discover -s tests -v` with Python 3.11 or newer.
2. Build the ZIP with `python scripts/build_bundle.py`.
3. Confirm the GitHub Windows test matrix passes and download the bundle from
   the matching commit's Actions run.
4. Extract the complete ZIP into a new directory. Run `install.ps1` in
   PowerShell with a temporary `-InstallDirectory`. Repeat with `-Force` and
   confirm personal files remain intact.

## Target computer

1. Start Ollama and confirm the intended model appears in `ollama list`.
2. Run `start.cmd doctor --desktop` from the extracted bundle.
3. Run `start.cmd smoke --model MODEL_NAME`. Add `--embedding-model MODEL_NAME`
   when validating semantic search. These checks perform local inference.
4. Open `start.cmd`, send a message, save and reload a session, and review a
   change in a disposable workspace. Test refusal and restoration as well.
5. Evaluate retrieval on representative labeled documents. The included
   benchmark is synthetic and does not establish quality on personal data.

Record the commit, operating system, Python and Ollama versions, model names,
and results. Keep private prompts and workspace contents out of public reports.

## Outstanding evidence

### Windows workspace soak test

Set `$env:PYTHONPATH = "src"` in PowerShell. Choose a fresh local report path
for each run. Existing reports are never overwritten or appended to.

```powershell
python scripts/check_process_writes.py --rounds 50
python scripts/arsiv/soak_workspace.py --seconds 7200 --workers 4 --report "$env:TEMP/eminhub-soak.jsonl"
python scripts/arsiv/summarize_soak.py "$env:TEMP/eminhub-soak.jsonl" --minimum-seconds 7200 --minimum-workers 4
```

The summary exits with 0 for a completed run meeting the requested duration,
1 for an unfinished run or unmet duration or worker count, and 2 for an invalid report. Older logs with
only minute samples have no completion record. Do not combine runs to reach
the duration target. Review gaps longer than the 60-second sampling period
for missing samples or system suspension. One worker skips
contention checks. Memory figures are sampled working-set bytes, so peaks
between samples may be missed. A positive delta alone does not prove a leak.

### Selected edit and recovery exercise

Run `python scripts/arsiv/soak_recovery.py --seconds 600 --report "$env:TEMP/eminhub-recovery.jsonl"`
with the same environment and a fresh report path. The exercise rotates two
selected files out of five in temporary directories. Each cycle checks either
an external edit before approval or a byte-exact restore across mixed UTF-8
BOM and newline formats. Each restore must preserve a later edit to a third,
unselected file. The last record must have `completed` set to true.

Validate the duration, expected conflict count and largest sampling gap.
The example allows 15 seconds of scheduling overhead per minute.

```powershell
python scripts/arsiv/summarize_soak.py "$env:TEMP/eminhub-recovery.jsonl" --recovery --minimum-seconds 600 --max-gap 75
```

### Interrupted batches

```powershell
python scripts/arsiv/soak_interruptions.py --seconds 600 --report "$env:TEMP/eminhub-interruptions.jsonl"
python scripts/arsiv/summarize_soak.py "$env:TEMP/eminhub-interruptions.jsonl" --interruptions --minimum-seconds 600 --max-gap 75
```

The test interrupts a batch after each of five writes. It combines those
points with an external edit to each file in turn or no external edit.
A successful report requires all 30 combinations. Each rotation restores
60 unchanged results and leaves 40 files for manual review. A second
review must propose no further writes. This simulates loss of normal rollback
in a temporary directory. It does not exercise power loss or disk failure.

Version 2 journals include a SHA-256 checksum covering the ordered entries.
Version 1 journals remain readable without that check. Checksums detect
accidental corruption. Review the diff and use a trusted original journal
because anyone who can rewrite the file can recompute the checksum.

Compare the implementation with the original specification when its contents
are available. Record unresolved requirements before declaring a release ready.
