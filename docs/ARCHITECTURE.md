# Architecture

## Windows Studio project journal

The Windows app embeds its interface in `main.rs`. The shared script loads
`app.js`, `chat.js`, `code.js`, `tools.js` and `vault.js` in order. The journal keeps
`tasks.js` and `bridge.js` inside the private scope of `board.js`.

```mermaid
flowchart LR
    UI[WebView2] -->|command| IPC[ipc.rs]
    IPC --> B[board.rs] --> BK[board/backup.rs]
    IPC --> T[tools.rs] --> W[workspace.rs] --> S[workspace/search.rs]
    IPC --> R[research_task/progress.rs]
    IPC --> C[chat.rs]
```

`board.rs` validates revisions, Markdown and tasks. `board/backup.rs`
handles backups and restores. project_draft.rs stores one optional DPAPI
snapshot per Windows account. A draft permits missing evidence while a saved
completed task requires it. free_ai.rs is isolated from the local chat adapter.
The UI supplies a preview string and a per-request key. A background thread
uses WinHTTP after native confirmation. Self-tests intercept this request
before network access. No model result can call a project write operation.

## Coding

`code.js` uses the existing local chat transport. A folder selection lists
paths. Only an explicitly selected file is read for the next message.
`codeRead` and `codeReview` check the active project key. Only a complete
single code block from that reply can propose a replacement for the selected
path. The binding lives in memory outside the serialized conversation.
`edit::Plan` checks the source again before a journaled write. Saving a new
code block uses a native picker and `save_new`. Neither route runs model output.

## Local runtime

The Python package `src/eminhub/runtime` is independent of Windows Studio.
A thread is one local conversation. A turn groups the events for one request.
An item represents a message or action. The JSON-RPC envelope and method names
are validated by `protocol.py`. No server or background worker starts.

`policy.py` defaults to read-only. A candidate write must pass Workspace
checks and additional protected-directory rules. Path checks do not authorize
writes. The command list matches exact argument lists and executes nothing.
`rollout.py` stores one JSONL file per thread in an existing trusted private
directory outside the project. Use one writer. Records are plaintext.
Inline Base64 images are summarized and oversized output is truncated.
Each line is limited to 64 KiB. Oversized metadata is rejected.

```text
eminhub rollout --sessions DIR list
eminhub rollout --sessions DIR inspect THREAD
eminhub rollout --sessions DIR fork THREAD --turn TURN
```

These commands operate on runtime records only. Classic chat archives are
separate. Restoring events does not replay commands or changes.

Planned stages in order are reviewed patches with checkpoints, a bounded
command runner, an interruptible local model loop over JSON-RPC, then CLI,
doctor and Tk integration. No additional Python dependencies are required
for the current session layer.

## Components

The CLI and Tk desktop interface call shared chat, memory, research and
workspace services. Ollama handles local chat and embedding requests. The
workspace service resolves paths and reviews text changes. Knowledge search
reads selected text files. The optional semantic index stores embeddings in
SQLite outside the workspace. An optional SearxNG client reaches only a local
server. The MCP server exposes read-only workspace operations over standard
input and output.

## Data flow

A chat message is sent to the configured loopback Ollama endpoint with a bounded
window of recent conversation. Full history remains in memory until cleared.
Users can save sessions explicitly or enable terminal session autosave.

A workspace edit starts with a selected root and a relative path. The workspace
service creates a diff and captures the original content hash. Terminal and
desktop interfaces display the diff and request approval. A local model can
propose a replacement for one selected file. Applying the proposal checks the
hash again and replaces the file.

## Decisions

Python and the standard library keep the first version easy to run on Windows. Tkinter supplies the desktop interface. Ollama runs as a separate local process. MCP uses a separate stdio process and exposes no write or command execution tools.

## Limits

Chat history can be saved explicitly. Optional SQLite notes support lexical
ranking, and a local configuration selects installed models by keyword.
The Python archive requires a Python installation. Optional semantic retrieval
uses a local Ollama embedding model and an incremental SQLite index. The index
is bound to one workspace and embedding model, and search checks file hashes
before returning excerpts. The Windows ZIP includes a PowerShell installer.
The application does not execute model-generated commands. Windows directory
handles and file identity checks reduce filesystem races, but hostile local
processes can still cause conflicts. See [Security](SECURITY.md).

## Research boundaries

A model returns a JSON list of up to four read operations. The application
validates tool names and arguments, displays the plan, and waits for approval.
Available sources include workspace text, saved notes, an optional semantic
index and an optional local SearxNG server. Results are capped before they
reach the answer model. The app lists actual source identifiers separately
from any model written citations. SearxNG can send approved queries to its
configured external engines.
