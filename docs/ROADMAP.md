# Roadmap

## Implemented foundation

- Python package, Windows launch script and command line
- Local Ollama model listing and chat
- Tk desktop chat, file attachment and explicit session save and load
- Workspace text search and reviewed text replacement
- Terminal diff review for workspace text changes
- Model generated single-file proposals with explicit diff approval
- Read-only MCP server and connection guide
- Core checks for path restrictions, approval, sessions and local endpoints
- Explicit SQLite notes with local lexical ranking
- Atomic JSON export and import for local note backups
- Optional automatic note context for terminal and desktop chat
- Configurable local model routing in CLI and desktop chat
- Portable Python archive builder and distribution smoke test
- Windows launcher with virtual environment, archive and Python or uv fallbacks
- Bounded MCP input and JSON-RPC validation
- Reviewed local research across workspace files and explicit notes
- Optional reviewed web search through a local SearxNG instance
- Optional local semantic index with incremental updates
- Local environment diagnostics for Python, Tkinter and Ollama

## Work remaining

- Compare implementation with the full project specification.
- Harden filesystem access against concurrent path changes and Windows junctions.
- Evaluate semantic ranking quality against real user data.
- Define additional approved tool workflows against the specification.
- Validate interactive desktop flows and actual Ollama inference on Windows.
- Validate Windows installation and distribution on a clean machine.
