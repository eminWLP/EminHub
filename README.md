# EminHub

## EminHub Studio

[Proje merkezi ve kullanım rehberi](desktop/README.md) · [Ürün tasarımı](docs/EMINHUB_TASARIM.html)

EminHub **[Sohbet](desktop/README.md#sohbet-ve-work)** ile açılır. Proje işleri için **Work** seç. Mevcut kodu
değiştireceksen önce klasörü ve dosyayı seç. Yerel modelin önerisini
inceledikten sonra kaydedebilirsin.

Choose **Projelerim** to open the local project journal. Save a verified result, a source
and the next action, then resume after restarting. The manual AI handoff only
prepares selected text. Studio 0.3 also supports an optional one-shot
OpenRouter request with a user-provided key and native confirmation.
Local chat is optional. The journal includes tasks and full-history backup.

The [continuous development plan](docs/STUDIO_PLAN.md) tracks current priorities
and explains how to choose the next improvement after each release.

Build the Rust desktop and CLI with `./scripts/build-desktop.ps1 -Preview`.
Open `dist/EminHub-Studio/EminHub.exe` and choose **İkinci beyin** to
capture decisions, sources, tasks and session summaries in a local Markdown
folder. See [the desktop guide](desktop/README.md) for recovery, search
and the optional agent workflow.

[Yerel Python çekirdeği ve oturum kayıtları](docs/ARCHITECTURE.md#local-runtime)

## Rust desktop for Windows

The Windows package includes EminHub.exe and eminhub-cli.exe. Both use
the shared Rust library in desktop/src. No Python runtime is needed for
either executable. The CLI supports read-only MCP, notes, local model
routing, checkpoint reviews and lexical or semantic search. Run
`dist\EminHub-Rust\eminhub-cli.exe --help` for commands.

Run `dist\EminHub-Rust\EminHub.exe` after building with
`./scripts/build-desktop.ps1`. Keep the WebView2 loader beside the executable.
See [desktop instructions](desktop/README.md) for requirements and differences
from the Python workspace tools.

## Local memory and agent skills

For daily agent work start with AGENTS.md and the local hafiza/dizin.md.
Only the blank decision template is shared. On a fresh checkout ask before
creating the local index. The following optional commands are for the
classic clone feature, which uses its own memory directory.

Run `python scripts/kontrol.py` with Python 3.11+ and Git from the project
root. If Windows only provides a Python alias and uv already manages a
local interpreter, use `& (uv python find --offline) scripts/kontrol.py`
in PowerShell. The check needs no packages or running model.

The gate checks document sizes, scans tracked files in the Git index and
working tree, then runs unittest discovery. It exits with code 2 on failure.
Review untracked files separately. Pattern matching can miss sensitive data.
No hook is installed.

### Optional classic memory initialization
Existing personal memory is never replaced by this command.

```powershell
$env:PYTHONPATH = "src"
python -m eminhub clone init-memory
python -m eminhub clone init-memory --approve
python -m eminhub clone audit
```

All `memory/` content is local and ignored by Git. Shareable ZIP exports contain
an empty memory index and public templates. Review other files before sharing.
If personal information was previously committed, ignoring it does not remove
it from Git history.

Canonical recipes live in `skills/`. Build discovery wrappers for Codex and
Antigravity in a new staging folder with
`python -m eminhub clone adapters --output dist/agent-discovery --approve`.
Review the generated `.agents/skills` directory before copying it into the
repository root. The wrappers read the canonical recipes. Regenerate them
when names or descriptions change. Client discovery must be checked in the
client itself.

See [local development and recovery](docs/YEREL_GELISTIRME.md) for commands.
See [implementation status](docs/IMPLEMENTASYON_DURUMU.md) for verified
results and remaining acceptance work.

## Local thinking mode

With a compatible installed Ollama model, use
`python -m eminhub chat --model qwen3:8b --stream --no-think` for short
questions. The same switch works with `gui` and `smoke`. Use `--think` to
request thinking or omit both switches for the model default. The choice
applies to all chat requests in that launch, including routed models and
structured responses. It is not saved in the profile or session. A model
that does not support this option may reject the request.

Use the **Agent handoff** menu or `eminhub handoff --help` to prepare a local task preview for Codex or Antigravity. See the [Turkish handoff guide](docs/AJAN_DEVRI.md).

EminHub is a local AI workspace for Windows. It provides a desktop chat interface, a command line, local Ollama integration, text search and a read-only MCP server. The workspace editor shows changes before applying them with your approval.

## Requirements

- Python 3.11 or newer with Tkinter
- Ollama running on your computer
- A model installed in Ollama

## Start on Windows

From the repository directory in PowerShell, start with the included launcher.
It uses an existing virtual environment, a built Python archive, or a local
Python or uv installation:

```powershell
.\scripts\start.ps1 -Mode doctor
.\scripts\start.ps1 -Mode gui
```

For a reusable Windows startup profile, select an installed model first.

```powershell
ollama list
.\scripts\start.ps1 -Mode status
py -3 -m eminhub configure --model MODEL_NAME
```

The last command requires the package to be installed or `src` on `PYTHONPATH`.
Alternatively, after building the portable bundle, use
`start.cmd configure --model MODEL_NAME`. The normal launcher reads the saved
profile automatically. Add `--with-notes` or `--save-session` to opt into local
storage. Existing profiles are preserved unless `--force` is supplied.

If you prefer an installed command and have the Windows `py` launcher, create
a virtual environment:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
ollama list
.\.venv\Scripts\eminhub.exe status
.\.venv\Scripts\eminhub.exe doctor
.\.venv\Scripts\eminhub.exe gui
```

Use `ollama pull MODEL_NAME` if you need to download a model. Model downloads require an internet connection. Local inference uses your computer's resources.

EminHub lists models reported as local by Ollama and checks the list again
before sending chat or embedding data. Cloud names and entries marked with
remote model or host metadata are rejected. Use the exact name shown by
`ollama list` or omit the `:latest` tag. For an additional server-side
boundary, disable cloud features in Ollama and restart the server. Trust the
local Ollama server and its model configuration.
Use `eminhub gui --language tr` for Turkish main window controls. Some
dialogs and error messages remain in English.
The `doctor` command checks Python, Tkinter, Ollama and installed models. It
can also check a selected directory with `doctor --root DIRECTORY`.
Use `doctor --model MODEL_NAME` for a short local chat inference check or
`doctor --embedding-model MODEL_NAME` for an embedding check.

## Commands

```powershell
.\.venv\Scripts\eminhub.exe chat --model MODEL_NAME
.\.venv\Scripts\eminhub.exe search --root C:\Projects\Notes "search term"
.\.venv\Scripts\eminhub.exe mcp --root C:\Projects\Notes
```

The MCP command communicates over standard input and output. Configure an MCP client to launch the executable with `mcp --root` and the selected directory. The server exposes read and search tools.

Use `eminhub search --root DIRECTORY --ranked "python install"` to rank
matching lines by query terms. The MCP server also exposes `ranked_search`.
Use `eminhub files --root DIRECTORY` or the MCP `list_files` tool to list
eligible paths and sizes without reading file contents.

## Workspace changes

Create a backup before editing with
`eminhub checkpoint create --root DIRECTORY --output BACKUP.json a.txt b.txt`.
Store the backup outside the workspace. Review restoration with
`eminhub checkpoint restore --root DIRECTORY BACKUP.json --dry-run`.
Replace `--dry-run` with `--select` to restore specific files. Enter the displayed
numbers, for example `1,3`, then confirm the filenames with `APPLY`. Press Enter
at the selection prompt to cancel. Without either flag, approval covers all changes.
The same options work with `checkpoint recover`. Files requiring manual review
are listed separately and cannot be selected for automatic recovery.

Open Workspace in the desktop interface and select a directory. Enter a relative file path, load the file or enter replacement text, then review the diff. Approval applies the displayed replacement. A changed source file requires a new review.

For terminal review, prepare a UTF-8 replacement file and run
`eminhub edit --root C:\Projects\Notes --path note.txt --from-file C:\Private\replacement.txt`.
The command displays a diff and applies it only after you type `APPLY`.
Use `--dry-run` to see the diff without a confirmation prompt.

For a model generated change to one file, run
`eminhub suggest --root C:\Projects\Notes --path note.txt --model MODEL_NAME "Improve the wording"`.
The replacement is limited to 64,000 characters. The existing file must fit
within 16,000 characters for the model request. Review the displayed diff before
typing `APPLY`. A changed file requires a new proposal.
The desktop Workspace window also has an Ask model button for this workflow.
For up to five files, put the instruction before the variable-length path list.

```powershell
eminhub suggest-batch "Improve clarity" --root DIRECTORY --model MODEL_NAME --paths a.txt b.txt c.txt --dry-run
```

Replace `--dry-run` with `--select` to choose numbered changes after reading
the diffs. Enter `1,3` to select the first and third files. Review the filenames
and type `APPLY` to approve. An empty selection cancels. Omit both flags to
review all files together. Selected files are checked before writing. On a
partial failure, review the rollback result and any recovery directory.
The Workspace window also offers Batch suggestion. Enter relative paths as a
JSON array and review the combined diff before applying.

## Documentation

- [Türkçe hızlı başlangıç](docs/BASLANGIC.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Security](docs/SECURITY.md)
- [Development](docs/DEVELOPMENT.md)
- [Release verification](docs/RELEASE_CHECKLIST.md)
- [Roadmap](docs/ROADMAP.md)
- [Changelog](CHANGELOG.md)

## Current limits

Chat sessions can be saved manually or saved after each successful terminal answer with `--session`. Plain text search, optional semantic search and reviewed read-only retrieval are available. EminHub does not run model proposed commands. A native Windows installer is still planned. Review the security document before selecting a workspace containing private files.

The chat retains full conversation history locally while sending at most
32,000 characters of recent history to Ollama. A single message is limited to
8,192 characters and a chat attachment to 16,000 characters.
An individual model response is limited to 65,536 characters.

## Sessions and file context

The desktop interface can save and load conversations and attach a selected UTF-8 file to the next message. Attachments become part of the conversation and are included in saved sessions.
Use `eminhub gui --session C:\Private\eminhub-desktop.json` to restore a
conversation on launch and save after each successful answer. New chat clears
that session file. Loading another chat also updates the configured autosave
file. It contains the full conversation as plain text.
Use `eminhub session inspect chat.json` to view session metadata or
`eminhub session export chat.json --output chat.md` to create a Markdown copy.
Export requires a new output filename.
The desktop Export chat button writes the current conversation to a new
Markdown file without requiring a saved session first.
Changing the selected model in the desktop interface keeps the current
conversation. Use New chat to clear its history.

Terminal chat supports `/save PATH`, `/load PATH`, `/attach PATH`, `/find QUERY` and `/quit`. Start chat with `--root DIRECTORY` to enable workspace attachment and search.
Add `--stream` to display terminal responses as they arrive. Interrupted
responses are not added to the conversation history.
The desktop interface also accepts `gui --stream`. Its Stop button cancels
when the next response chunk arrives. The partial response stays visible and
is excluded from saved conversation history.
Use `/files ["src/main.py","README.md"]` to attach up to eight workspace files
within the total attachment limit. The desktop has an Attach files button.
Use `chat --model MODEL_NAME --session C:\Private\eminhub-chat.json` to
resume an existing session and save after each successful answer. Session files
contain your complete conversation as plain text.

## Local notes

Rank notes by words with `eminhub memory --database PATH retrieve "query"`.
Chat context and desktop note search use local lexical ranking. Ranking considers
the first 4,000 characters of the 1,000 most recent notes and returns matching
notes in full. This does not perform semantic or embedding search.

Launch the desktop interface with `eminhub gui --memory-db C:\Private\eminhub.sqlite3`
to save, search and attach notes from the interface.
The note search window also supports deleting a selected note and exporting
or importing JSON backups.

The optional SQLite note store saves only notes you explicitly add. The database
contains plain text. Keep it in a private directory outside the repository.

```powershell
.\.venv\Scripts\eminhub.exe memory --database C:\Private\eminhub.sqlite3 add "A note"
.\.venv\Scripts\eminhub.exe memory --database C:\Private\eminhub.sqlite3 search "note"
.\.venv\Scripts\eminhub.exe memory --database C:\Private\eminhub.sqlite3 export C:\Private\notes-backup.json
.\.venv\Scripts\eminhub.exe memory --database C:\Private\restored.sqlite3 import C:\Private\notes-backup.json
.\.venv\Scripts\eminhub.exe chat --model MODEL_NAME --memory-db C:\Private\eminhub.sqlite3
```

In chat, use `/remember TEXT` to save a note, `/recall QUERY` to search,
`/context QUERY` to attach matching notes to the next message, and
`/forget ID` to delete a note. Attached notes are included in saved chats.
Manual and automatic note attachments include up to three notes shortened to
2,000 characters each; note search and backups retain the full text.
Add `--auto-memory` together with `--memory-db` in terminal or desktop chat
to attach up to three relevant saved notes automatically. Each attached note
is shortened to 2,000 characters. Manually attached notes take precedence.
Backups contain full note text. Import adds missing notes and stops without
changes when a note ID already belongs to different content.

## Run core checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Portable Python archive

Build and run the archive with Python 3.11 or newer. Tkinter is required for
the desktop interface and Ollama is required for inference.
Successful GitHub Actions runs also provide an `eminhub-windows-bundle`
artifact for seven days. Extract the artifact and its included Windows ZIP,
then run `start.cmd`. Python and Ollama are still required for chat.

Build the same bundle locally with `python scripts/build_bundle.py`.
Extract the ZIP and run `install.ps1` from PowerShell to install locally.
The installer verifies the bundled checksums and uses the selected Python
executable. Use `-Force` to update an existing installation. The checksums are
unsigned. See [Security](docs/SECURITY.md) before running a package.

Use `eminhub status --details` to inspect local model capabilities. Use
`eminhub smoke --model MODEL_NAME` for live inference checks. These require
Ollama to be running. Search saved conversations with
`eminhub session find DIRECTORY "query"`.

```powershell
eminhub backup create --output backup.zip --session chat.json --notes notes.sqlite3
eminhub backup restore backup.zip --directory NEW_DIRECTORY
```

Backups contain private plaintext. Restoration requires a new directory.

```powershell
python scripts/build_zipapp.py --output dist/eminhub.pyz
python dist/eminhub.pyz --help
python dist/eminhub.pyz gui
```

See [MCP connection](docs/MCP.md) for client configuration.

## Local model routing

For repeatable startup, pass `--profile docs/profile.example.json` to
`eminhub chat` or `eminhub gui`. Copy the example to a private location and
set your installed model. Profiles may contain model, memory_db, route_config,
index_db, embedding_model, auto_memory, searx_url, session, root and stream settings.
Only options supported by the selected command are used. Explicit command
line values take precedence. Keep private paths and settings out of Git.
The desktop Save profile button writes the current startup settings to a
selected JSON file. Start it again with `eminhub gui --profile PROFILE_PATH`.

Create a JSON file containing installed Ollama model names, for example
`{"general":"llama3.2","code":"qwen2.5-coder","research":"llama3.2"}`.
Preview a selection with `eminhub route --config routes.json "Python code"`.
Use `eminhub chat --route-config routes.json` to select a model for each message.
The desktop interface supports the same configuration with
`eminhub gui --route-config routes.json`. Routed conversations retain their history
when the selected model changes.
Routing uses keyword matching and falls back to the configured general model if
the specialist is unavailable. Model names must match `ollama list`.

## Reviewed local research

Use `ask --rounds 3` to allow up to three research rounds. Each round
requires approval and can use evidence from earlier rounds. Repeated reads
are skipped and total evidence remains bounded.

The `ask` command joins workspace files and saved notes for a single question.
It shows the model's proposed read steps and waits for `yes` before reading.
Only file reads, workspace search and note retrieval are supported.

```powershell
eminhub ask --model MODEL_NAME --root C:\Projects\Notes --memory-db C:\Private\eminhub.sqlite3 "How does this project start?"
```

The selected root limits file access. Model generated plans are checked for
allowed steps and paths. Responses may still be inaccurate, so check cited files.
The desktop interface has a Local research button with the same review step.
It asks whether to include a workspace; configured notes or local web search
can be used without selecting a folder.
After installing a new Ollama model, use Refresh models in the desktop window.

## Optional web search

If you run SearxNG locally with JSON responses enabled, use
`eminhub web --searx-url http://127.0.0.1:8080 "project setup"`.
Add `--searx-url http://127.0.0.1:8080` to `ask` or `gui` to make web
search available in reviewed research plans. EminHub connects only to a
loopback SearxNG server. That server may send approved queries to its configured
external search engines. Search results contain titles, links and short
snippets. EminHub does not download result pages in this workflow.

## Optional semantic search

To evaluate retrieval, create a JSON file containing cases such as
`[{"query":"installation","expected":["guide.md"]}]`. Run
`eminhub evaluate --root DIRECTORY --cases cases.json`. Add
`--index-db INDEX_PATH --model EMBEDDING_MODEL` to evaluate hybrid search.
The report measures recall and reciprocal rank over distinct returned paths.

After building an index, combine lexical and semantic results with
`eminhub hybrid --root DIRECTORY --database INDEX_PATH --model EMBEDDING_MODEL "query"`.
The output lists the sources that contributed to each result.

Install an Ollama embedding model locally, such as `embeddinggemma`. Build an
index for a selected workspace and search it with the same model.

```powershell
ollama pull embeddinggemma
eminhub index build --root C:\Projects\Notes --database C:\Private\notes-index.sqlite3 --model embeddinggemma
eminhub index status --root C:\Projects\Notes --database C:\Private\notes-index.sqlite3 --model embeddinggemma
eminhub index query --root C:\Projects\Notes --database C:\Private\notes-index.sqlite3 --model embeddinggemma --text "project setup"
eminhub ask --root C:\Projects\Notes --model YOUR_CHAT_MODEL --index-db C:\Private\notes-index.sqlite3 --embedding-model embeddinggemma "How do I set up this project?"
eminhub gui --index-db C:\Private\notes-index.sqlite3 --embedding-model embeddinggemma
```

With an index database and embedding model configured, the desktop Build index
button can create or update the index for a selected workspace. Index status
checks for changed or missing indexed files without calling the embedding model.
The build progress window can stop after the current embedding request.
Completed files remain indexed and the next build resumes from them.

Indexing is incremental. Run `index build` again after files change. Each run
updates up to 50 changed files. The index stores text excerpts and vectors as
plain text in SQLite, so keep its database in a private directory outside the
workspace. Search verifies a file has not changed before showing a match. The
`index status` command reports indexed chunks and changed or missing files
without requesting an embedding from Ollama. The index is limited to 1,000
excerpts and reads text files up to 1 MiB each.
At most the first 110,100 characters of each file are indexed. The build report
counts skipped and truncated files, and `complete: false` means another build
run is needed.

The index records the Ollama model's SHA-256 digest and vector dimensions.
Search and updates reject a changed model tag or an older populated index
without a recorded digest. Build a new index at a different database path
after changing the embedding model. Keep the old database until the new
index has been verified. Status checks remain available without Ollama.

## Digital clone workspace

See [Digital clone workspace](docs/DIGITAL_CLONE.md) for shared Codex and Antigravity instructions, Markdown memory, skills and local portability.
