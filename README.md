# EminHub

EminHub is a local AI workspace for Windows. It provides a desktop chat interface, a command line, local Ollama integration, text search and a read-only MCP server. The workspace editor shows changes before applying them with your approval.

## Requirements

- Python 3.11 or newer with Tkinter
- Ollama running on your computer
- A model installed in Ollama

## Start on Windows

From the repository directory in PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
ollama list
.\.venv\Scripts\eminhub.exe status
.\.venv\Scripts\eminhub.exe gui
```

Use `ollama pull MODEL_NAME` if you need to download a model. Model downloads require an internet connection. Local inference uses your computer's resources.

## Commands

```powershell
.\.venv\Scripts\eminhub.exe chat --model MODEL_NAME
.\.venv\Scripts\eminhub.exe search --root C:\Projects\Notes "search term"
.\.venv\Scripts\eminhub.exe mcp --root C:\Projects\Notes
```

The MCP command communicates over standard input and output. Configure an MCP client to launch the executable with `mcp --root` and the selected directory. The server exposes read and search tools.

## Workspace changes

Open Workspace in the desktop interface and select a directory. Enter a relative file path, load the file or enter replacement text, then review the diff. Approval applies the displayed replacement. A changed source file requires a new review.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Security](docs/SECURITY.md)
- [Development](docs/DEVELOPMENT.md)
- [Roadmap](docs/ROADMAP.md)

## Current limits

Chat history is kept in memory. Search uses text matching. Persistent memory, automatic tool execution and an installer remain future work. Review the security document before exposing a workspace containing private files.

## Sessions and file context

The desktop interface can save and load conversations and attach a selected UTF-8 file to the next message. Attachments become part of the conversation and are included in saved sessions.

Terminal chat supports `/save PATH`, `/load PATH`, `/attach PATH`, `/find QUERY` and `/quit`. Start chat with `--root DIRECTORY` to enable workspace attachment and search.

## Run core checks

```powershell
.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v
```

See [MCP connection](docs/MCP.md) for client configuration.
