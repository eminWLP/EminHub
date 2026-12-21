# Development

## Python search coverage

Use `python -m eminhub search --root . --ranked --status "query"`.
Omit `--ranked` for substring matching. The MCP tools `search_files` and
`ranked_search` accept an optional boolean `status`. Without it, callers
receive the original array. With it, inspect `rows`, `scanned`, `skipped`,
`bytes`, `limited` and `limits`. An empty partial result is inconclusive.

The scan stops at 10,000 visited filenames or 64 MiB of input. A file over
1 MiB, a failed read or invalid UTF-8 increments the skipped count. Private
paths are excluded before reading. The byte count includes invalid UTF-8.
The limits array can contain `entries`, `bytes`, `candidates` (10,000 ranked
matches) or `results`. Plain search stops as soon as the requested number
of results is reached, even if the final match is also the last line.
The classic browser warns about incomplete results and clears previous
selections as soon as a replacement search begins.
Use Ctrl+F to focus the search box, Down to select the first result,
Enter to open it and Escape to close the browser.

`hybrid --status` reports lexical coverage, semantic hit count and merged
result count. The lexical counts do not certify semantic index freshness.
Check `incomplete_lexical_scans` in evaluation reports before comparing
retrieval scores. Applying the result cutoff alone does not increment it.

Semantic queries score one vector at a time and reconstruct the returned
line and excerpt from the current source after checking its digest. A stale
source is skipped. This check does not certify the ranking of a modified
index. Rebuild an untrusted index from local sources.

Studio file search scans up to 10,000 directory entries and 64 MiB of
eligible text. Ranked search considers at most 10,000 matching lines and
returns up to 20 results. Plain search returns up to 20 results in the UI.
The UI reports when the scan or result limit is reached. A limit may be
reported when the final entry coincides with the cap.
Use the CLI commands `search-status KLASOR SORGU` and
`ranked-status KLASOR SORGU` to obtain rows and the `searchLimited` flag.
The existing `search` and `ranked` commands still return arrays.
For ranked queries, both engines score complete matching lines and return
excerpts of at most 500 characters. Full candidates occupy memory until
ranking finishes. With a complete scan, 20 matches at a limit of 20 leave
the ranked limit flag off and 21 turn it on. Rust counts CR, LF and CRLF
as line breaks and treats Greek final sigma like ordinary sigma.

## Review a local Studio durability run

Run `pwsh -File scripts/arsiv/test-studio-soak.ps1 -Seconds 3600` and confirm
the runner exited successfully. In the corresponding dist/studio-soak-*
directory, pass both logs to the verifier from the repository root.

```powershell
python scripts/arsiv/summarize_soak.py "$run/studio-soak.jsonl" --studio --minimum-seconds 3600 --memory-csv "$run/memory.csv" --max-gap 20 --check-completion
```

Set $run to that directory first. Completion verification compares the exit
status, duration, cycle count and SHA-256 hashes of the runner and logs with
completion.json. The hashes detect accidental changes and do not authenticate
the author. Memory sample coverage and maximum gap are checked too.
Older runs lack this file. For these runs omit --check-completion
and inspect the original process exit separately. Each cycle runs a synthetic stream, notes, vault backup,
restore, search, task handoff review and chat prompt assembly. Timings exclude the five-second pause. Memory samples
are the test process working set, not GPU memory or a live model.

## Measure offline project navigation

Run `python scripts/arsiv/benchmark_studio_windows.py --runs 20 --output dist/navigation.jsonl`
with a new output filename. Use --exe for a different local build. Startup
ends at the offline model-list request handler. The two project timings
measure synchronous JavaScript work for an in-memory switch and the shortcut
in the search dialog. They exclude rendering after the handler returns.
Elapsed time covers the whole self-test including process startup and exit.
Normal and compact windows alternate.

## Measure local Studio response times

Use a freshly built Studio package with locally installed Ollama and Qwen3 8B.
Add `--repeats 10` to measure ten warm requests with the same prompt.
The minimum, median and maximum exclude cold startup and the cancellation
retry. Prompt caching can improve these numbers. Measure varied prompts
separately before estimating normal chat latency.

Run `python scripts/arsiv/verify_studio_live.py --compare --cancel`. The script
starts an isolated loopback server and checks model residency with /api/ps
before the cold and warm requests and the subsequent cancellation trial.
Use `--cancel` alone for a separate server without a warm-up request.
The deterministic counterpart is `python scripts/verify_studio_cancel.py`.

The fixture holds the original response open until the retry joins the
queue in an isolated SQLite database. It checks that the UI receives the
wait event, that the retry queries model residency after the first response
and that only the retry completes. This fixture does not measure Ollama speed.

Use `cargo test --manifest-path desktop/Cargo.toml --locked --offline --lib gpu::`
for lock contention and failure cases. The production wait limit is 250 seconds.
The timeout test uses a 40 ms limit against an occupied lock. A timeout records
`failed` with `queue_timeout`, a lock error records `failed` with `worker_lock`,
and user cancellation while waiting records `cancelled` with reason `queue`.

The fields `queue_ms` and `retry_queue_ms` measure only the time spent
acquiring the local worker lock. They exclude device selection and model
loading. The end-to-end timings already include this wait.

Times are milliseconds from Send to the first nonblank text handled by
WebView2 and to completion. During cancellation, first_ms belongs to the
original request. retry_first_ms and complete_ms start at retry. cancel_ui_ms
measures the synchronous Stop handler. The model may still be generating.
Repeated prompts can benefit from context caching. Record build type and
sample count when comparing runs.

## Run the complete local check

Run `python scripts/kontrol.py --studio` for the repository checks, Python
suite, test matrix, Clippy and clean Studio verification below. Omit
`--studio` for the smaller Python check. No model account is required.

For repeated Windows checks, use the exact extracted candidate and a new log file.

```powershell
python scripts/arsiv/benchmark_studio_windows.py --exe PATH_TO_EXE --runs 20 --keep-going --output dist/windows.jsonl
```

The runner alternates normal and compact windows. A failed run records its
exit code and any reported stage and script coordinates. Coordinates refer to
the assembled HTML. With `--keep-going`, the runner completes the remaining
cycles and still exits with an error if any cycle failed. The default stops
at the first failure. Timing summaries require all cycles to pass.

## Verify the Studio source set on Windows

Run `python scripts/verify_studio_source.py` from the repository root with
Python 3.11+, PowerShell 7, Rust, cached Cargo dependencies and WebView2.
The verifier stages explicit build inputs and synthetic fixtures in a fresh
temporary directory. It runs the locked offline preview build, Rust tests
and both desktop self-tests. A successful run writes a versioned ZIP and
JSON report under `dist/verified`. Compare the ZIP's SHA-256 with the report.
The report records the compiler, input hashes, installed file hashes and the
CLI version. The verifier also installs into temporary storage and runs the
packaged GUI self-test. This checks the local
source set, not the contents of a Git checkout or a fresh Windows install.

When adding sources or fixtures, review the INPUTS tuple and run
`python -m unittest discover -s tests -p test_studio_source.py -v`.
Keep private files and previous build directories out of that list.

## Studio release switching on Windows

Only install a trusted local Studio ZIP. A matching SHA-256 checks integrity
and does not establish who created the package. Use the corresponding
verified build report from your own build or another trusted source.

```powershell
$report = Get-Item .\dist\verified\EminHub-Studio-*.json |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
$zip = [IO.Path]::ChangeExtension($report.FullName, '.zip')
$hash = (Get-Content -LiteralPath $report.FullName -Raw | ConvertFrom-Json).sha256
.\scripts\studio-release.ps1 Install -Package $zip -Sha256 $hash
.\scripts\studio-release.ps1 Status
.\scripts\studio-release.ps1 Launch
```

Install writes to a fresh subdirectory of %LOCALAPPDATA%\EminHub\StudioReleases.
After verification it switches active.json in one operation. Status verifies
the current release without launching it. Close the app before switching.
Run `./scripts/studio-release.ps1 Rollback` to select the previous verified
installation. Rollback changes binaries only. Back up data before upgrades.
The standalone ZIP and the Python installation remain separate. Old releases
and incomplete staging folders are retained, so monitor disk use.
The installer does not automatically execute the installed application.

## Studio search performance

After a preview build, run `python scripts/arsiv/benchmark_studio_search.py`.
The script uses temporary Turkish text and validates the exact filename
and line for each query. The default run has 1,000 documents and 100
queries after one initial lookup. Times include starting the CLI for
each query. This measures a warm file cache, not in-process UI latency.
Use `--output dist/search-run.json` for a fresh local report with the
binary hash and individual times. Existing reports are never overwritten.

## Windows desktop checks

Run `python scripts/arsiv/benchmark_studio_windows.py --output dist/window-run.jsonl`
to time 20 offline process launches with alternating window sizes. Each
sample includes startup, synthetic interface actions and process shutdown.
This does not measure the time to first visible content or model latency.

For an optional live run, `python scripts/arsiv/verify_studio_live.py` uses an
installed Ollama server and qwen3:8b on an ephemeral loopback port. It
disables cloud access and downloads nothing. The runner stops its own
server on completion. This test uses local compute and may occupy GPU memory.

Run `python scripts/check_test_matrix.py` to compare the test inventory with
Python discovery. Run `python scripts/verify_rust.py --preview --vectors` for
cross-client checks including task checkpoints, quota handling, sensitive
fields and a synthetic embedding server.

For a long synthetic search benchmark, add `--samples-log` with a new file
path to `scripts/arsiv/benchmark_studio_search.py`. Each measurement is flushed to
JSONL. Use `--check-log PATH` to verify completion and reconstruct the timings.
An interrupted log remains available for inspection and fails this check.
The executable fingerprint identifies the measured CLI. The benchmark does
not measure model latency or real-world retrieval relevance.

## Setup

Install Python 3.11 or newer and Ollama. Start Ollama and download a model suitable for your machine. From the repository root, create a virtual environment and install the package.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
ollama list
.\.venv\Scripts\eminhub.exe status
.\.venv\Scripts\eminhub.exe gui
```

For terminal chat, pass a model name from `ollama list`.

```powershell
.\.venv\Scripts\eminhub.exe chat --model YOUR_MODEL
```

## Structure

- `cli.py` starts the CLI. `cli_parser.py` defines options and `cli_commands.py` runs commands.
- `gui.py` wires the Tk window to `gui_panels.py` and `gui_files.py`.
- `workspace_ui.py` opens the editor. `workspace_ui_actions.py` handles review and recovery.
- `clone.py` exposes the portable workspace API. `clone_audit.py` checks files and `clone_sync.py` handles transfers.
- `chat.py` owns conversation state.
- `ollama.py` communicates with the local model service.
- `workspace.py` handles reviewed text changes.
- `knowledge.py` searches text files.
- `mcp_server.py` serves read-only MCP tools.
- `assistant.py` reviews read-only research plans and reports actual sources.
- `semantic.py` stores and searches optional local embeddings.
- `suggest.py` proposes single-file changes for diff review.
- `memory.py` stores explicit notes and supports JSON backups.

Run the standard-library test suite from the repository root with
`python -m unittest discover -s tests -v`. The `build_zipapp.py` script in
`scripts` creates a portable Python archive for machines with Python installed.
GitHub Actions runs these checks on Windows with Python 3.11, 3.12 and 3.13.
The test suite uses local HTTP stubs and does not require an Ollama model.
Use `python scripts/build_bundle.py` to create the Windows ZIP bundle.

Keep model output untrusted. Review changes before applying them. Avoid committing private workspace data.
# Live release verification

Run `eminhub smoke --model MODEL_NAME` on the target Windows computer with
Ollama running. Add `--embedding-model MODEL_NAME` to verify embeddings.
The command runs local inference and exits nonzero on failure. Record the
model names and report before declaring a release ready. CI uses fake providers
and cannot establish live model compatibility.

## Read a selected local document

The classic Python CLI can extract a selected DOCX or PDF without uploading it.

```powershell
python -m eminhub document-read --root PROJECT_FOLDER relative/path.docx
```

DOCX extraction uses the standard library and returns paragraph numbers.
PDF extraction requires the optional `pypdf` package and returns page numbers.
The workspace input limit is 1 MiB. Extracted text is limited to 100,000
characters. Encrypted PDFs and scanned pages without text are unsupported.
Use --query followed by a search phrase for up to 20 matching paragraphs
or pages with source positions. The limited flag signals additional hits.
The command does not automatically index documents or perform OCR.

## Password-protected JSON backups

Use PowerShell 7.4 or later. Export a Studio JSON backup into a private
folder first. The original JSON and restored JSON are plaintext. Keep
both private. The password cannot be recovered by EminHub.

```powershell
pwsh -File scripts/portable-backup.ps1 Protect original.json backup.ehportable
pwsh -File scripts/portable-backup.ps1 Restore backup.ehportable restored.json
pwsh -File scripts/test-portable-backup.ps1
```

Use the Studio restore preview on restored.json. Only use new target names.
The EHP1 envelope stores a 16-byte random salt, 12-byte nonce, 16-byte
authentication tag and AES-256-GCM ciphertext. EHP1 is authenticated as
additional data. PBKDF2-SHA256 derives 32 bytes from the UTF-16LE password
with 600,000 iterations. No Windows account identifier is used. This tool
wraps up to 128 MiB of JSON bytes. It does not validate the Studio schema.
Check the restored copy before relying on it. The tool writes to a temporary file beside the destination before renaming it.
An interruption can leave a temporary file, potentially plaintext on restore.

## Python symbol lookup

Run `python -m eminhub symbols --root . shared_path --limit 20` or use
the classic MCP tool `python_symbols` with a symbol and optional limit.
The parser never imports workspace modules. Definitions, imports and
possible calls include source lines. Alias recognition is file-local.
Same-name methods and shadowed names can produce false matches.
The process keeps up to 65,536 parsed entries from the last scan per workspace.
Files are hashed again on each scan so edits invalidate cached results.
The scan considers the first 1,000 eligible files, up to 300 Python files
and 16 MiB of Python input. Inspect limited and skipped before relying on
an empty result. File enumeration has its own 10,000-entry cutoff.

## Follow an active Studio run

Use `python scripts/arsiv/watch_studio.py RUN_DIRECTORY --status` for a read-only
snapshot. The state is waiting, running, stalled, failed or verified.
Only `verified: true` confirms the final check. A successful status command
can also mean that the process is still running. Remaining seconds refer
to the requested minimum and do not predict when the runner will exit.

Run `python scripts/arsiv/watch_studio.py RUN_DIRECTORY` in a separate terminal.
The watcher checks a two-hour minimum, exit receipt, hashes, memory coverage
and a 20-second maximum gap. Only a successful check writes verified-summary.json.
Repeated checks verify the logs again and preserve an identical summary.
A conflicting summary, receipt timeout or stalled log is an error.
For a shorter smoke run specify --minimum in seconds. Allow at least 45 seconds
to collect multiple working set samples at 15-second intervals.

## Inspect installed Studio versions

Run `./scripts/studio-release.ps1 -Action Storage` in PowerShell.
Pass `-Root` for a custom installation. The JSON report distinguishes
current, previous and unreferenced releases. Sizes count package files
in bytes, excluding workspace data. This command leaves all versions in place.
The clean build check compares the fresh install's inventory with the actual
file names, sizes and SHA-256 digests before starting the installed application.
