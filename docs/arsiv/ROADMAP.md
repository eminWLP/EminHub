# Roadmap

Use the [continuous Studio roadmap](../STUDIO_PLAN.md) for current priorities.
After each release, review the results and select the next measurable improvement.

For the classic Python client, see the [development plan](LUNA_PLAN.md) and [handoff notes](LUNA_STATUS.md).

See the [Turkish delivery plan](PLAN.md) for priorities, dependencies, estimates and release criteria.

## Implemented foundation

- Python package, Windows launch script and command line
- Local Ollama model listing and chat
- Tk desktop chat, bounded file attachments, explicit sessions and optional autosave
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
- Optional local semantic index with incremental updates and freshness status
- Local environment diagnostics for Python, Tkinter and Ollama with next steps
- Optional streaming chat, cancellation and desktop session autosave
- Workspace browser, ranked search and hybrid retrieval evaluation
- Reviewed batch suggestions and desktop note backup management
- Local startup profiles and Turkish main window labels
- Windows ZIP bundle and automated Windows Python test matrix
- Windows installer with checksum verification and installation/update tests
- Live Ollama verification command and desktop action
- Reviewed batch rollback for unchanged existing files
- Windows handle path checks and directory locks during reviewed writes
- Autosave conflict detection and synthetic Turkish retrieval benchmarks

## Work remaining

- Compare implementation with the full project specification.
- Continue testing filesystem access against concurrent path changes and junctions.
- Evaluate semantic ranking quality against real user data.
- Define additional approved tool workflows against the specification.
- Repeat live Ollama measurements with distinct prompts and long contexts.
  A local Qwen3:8b run covered cold and warm requests, cancellation and retry.
  Keep synthetic desktop smoke tests separate from model timing measurements.
- Validate Windows installation and distribution on a clean machine.
