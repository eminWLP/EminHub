# Changelog

## 0.2.0 — 2026-12-16

- Added reviewed local research with workspace files and explicit notes.
- Added optional semantic indexing with a local Ollama embedding model.
- Added model generated single-file suggestions with diff approval in CLI and desktop.
- Added deterministic local model routing and terminal chat session autosave.
- Added SQLite note retrieval, export and import.
- Added a portable Python archive builder and environment diagnostics.
- Bounded chat context, MCP input and local file reads.
- Added tests for Ollama HTTP requests, semantic search, approval flows and backups.

Known limits include unverified inference against an installed Ollama model,
filesystem races with hostile local users, and the absence of a native Windows
installer. The full project specification archive has not been compared to the
implementation in this environment.
