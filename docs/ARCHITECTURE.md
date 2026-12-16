# Architecture

## Components

The CLI and Tk desktop interface call the shared chat and workspace services. The Ollama client handles local HTTP requests. The workspace service resolves paths and reviews text changes. Knowledge search reads selected text files. The MCP server exposes read-only workspace operations over standard input and output.

## Data flow

A chat message stays in memory and is sent to the configured loopback Ollama endpoint. The response is displayed in the interface. Conversation history is cleared when a new chat starts or the application closes.

A workspace edit starts with a selected root and a relative path. The workspace service creates a diff and captures the original content hash. The desktop interface shows the diff and requests approval. Applying the proposal checks the hash again and replaces the file.

## Decisions

Python and the standard library keep the first version easy to run on Windows. Tkinter supplies the desktop interface. Ollama runs as a separate local process. MCP uses a separate stdio process and exposes no write or command execution tools.

## Limits

Chat history can be saved explicitly. Optional SQLite notes support lexical
ranking, and a local configuration selects installed models by keyword.
The Python archive requires a Python installation. Optional semantic retrieval
uses a local Ollama embedding model and an incremental SQLite index. The index
is bound to one workspace and embedding model, and search checks file hashes
before returning excerpts. Autonomous tool execution and a native installer
remain future work.
The workspace service needs additional hardening against concurrent filesystem
changes before use with hostile local users.
