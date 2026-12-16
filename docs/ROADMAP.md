# Roadmap

## Implemented foundation

- Python package, Windows launch script and command line
- Local Ollama model listing and chat
- Tk desktop chat, file attachment and explicit session save and load
- Workspace text search and reviewed text replacement
- Read-only MCP server and connection guide
- Core checks for path restrictions, approval, sessions and local endpoints

## Work remaining

- Compare implementation with the full project specification.
- Harden filesystem access against concurrent path changes and Windows junctions.
- Add persistent memory and retrieval if required by the specification.
- Add task routing and any additional approved tool workflows defined in the specification.
- Validate the desktop interface and actual Ollama inference on Windows.
- Complete installation and distribution requirements.
