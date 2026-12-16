# Changelog

## Unreleased

- Added strict local media inventory checks and per-file probe failure reporting.
- Added a soak report reader, explicit completion records and fresh-file checks.
- Added per-agent task filters, acceptance and quota rates and changes between periods.
- Fixed false specialist routing on partial words and kept late matches visible in long lines.

- Separated private memory from shareable templates and one-request attachments.
- Added reviewed export fingerprints, recovery journals and Git destination checks.
- Added skill discovery generation, asset verification and local task checkpoints.
- Added an independent synthetic retrieval set with line-level evaluation.

## 1.0.0 - 2026-12-16

- Made portable builds reproducible and added offline bundle verification.
- Added rollback for failed Windows application updates.
- Actual Ollama inference and clean-machine validation remain environment-dependent.

## 0.5.0 - 2026-12-16

- Added source locations, truncation warnings, removable attachments and desktop shortcuts.
- Added bilingual retrieval cases, latency percentiles and false-hit counts.
- Protected rollback against concurrent edits and limited MCP search inputs.
- Filtered remote Ollama models and bound semantic indexes to model digests.
- Rebuild legacy indexes at a new location. Keep the original until verified.

- Added Windows installation, update and SHA-256 package integrity checks.
- Added live Ollama smoke checks and retrieval comparison benchmarks.
- Added reviewed batch rollback, autosave conflict detection and Windows directory locks.
- Added startup profile setup, Turkish workflow dialogs and local endpoint validation.

- Added optional response streaming and cancellation in chat.
- Added workspace browsing, ranked and hybrid search, and retrieval evaluation.
- Added reviewed batch suggestions and desktop note management.
- Added Turkish desktop labels, local startup profiles and diagnostics.
- Added cancellable index builds and read-only index queries.
- Added a Windows ZIP bundle to GitHub Actions artifacts.
- Added session export and safeguards before replacing autosaved chats.

## 0.3.0 - 2026-12-16

- Added reviewed local SearxNG search and optional automatic note context.
- Added structured research plans, index coverage reporting and source labels.
- Improved desktop model refresh, chat continuity and attachment restoration.
- Preserved file mode during approved replacements and tightened MCP validation.
- Added multiple local Python launch paths to the Windows script.
- Added optional desktop session resume and autosave, index freshness status,
  and limits for individual model responses.
- Bounded manual note and file attachments before sending; clarified session
  save failures and environment diagnostics.
- Rejected Windows device names and ambiguous trailing dots or spaces in
  workspace paths.
- Added ranked workspace search, file listing and reviewed research integration.
- Added startup profiles, multiple file attachments and source file support.
- Added optional streaming responses in the terminal and desktop.
- Added Windows test automation for Python 3.11, 3.12 and 3.13.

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
