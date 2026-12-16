# Development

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

- `cli.py` provides command entry points.
- `gui.py` contains the desktop interface.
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
