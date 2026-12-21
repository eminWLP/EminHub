# Changelog

## Unreleased

### Windows Studio 0.3.0-preview.1

- Bugün ekranı, durum filtreleri ve kanıtlı görev kayıtları eklendi.
- Proje sürümleri, isteğe bağlı kurtarma ve tüm defter yedeği destekleniyor.
- Seçili kaynaklarla elle devir ve tek seferlik onaylı OpenRouter isteği eklendi.

### Arama ve değişiklik önizlemesi

- Python ve Rust sıralı aramada uzun kelimeleri tam satır üzerinden puanlıyor.
- Rust sıralı arama sonuç kesintisini bildiriyor. CR satırları ve Yunanca son sigma eşleşmeleri düzeltildi.
- Python değişiklik önizlemesinde CR ile biten satırlar için yanlış uyarı kaldırıldı.

### 20 Aralık 2026 · Studio üretim planları

- Seçilen araştırma satırlarından ayrı ve sürdürülebilir plan, kaynak doğrulama, önizleme ve yeni dosyaya teslim eklendi.
- TXT, HTML, CSV, örnek Rust programı, Orbit oyunu, yerel WebM, VTT ve yayın taslağı destekleniyor. Video kaydı ayrıca başlatılır.
- Temiz derlemede WebView2 bağımlılığı ve süreç ölçümleri denetlendi. Windows bağlantıları ve canlı sağlayıcı onayı açık. Yayın kapalı.

### 19 Aralık 2026 · Yerel doğrulama

- Studio görev geçmişine 20 kayıtlık sayfalar, durum filtresi, bağımsız etkin görev ve kota belirsizliği eklendi.
- SQLite şema ve yan dosya kontrolleri, süreç ağacı, kota kesintisi, sürüm ve yetki testleri genişletildi.
- CLI capabilities ve word-count, yerel üretim örnekleri ve ölçümler eklendi. [Kabul günlüğü](docs/LOCAL_VALIDATION.md) açık sınırlamaları içerir. Yayın kapalı.

### Studio 0.2.0-preview.1

- Phase 3 preserves independent project searches and resumable checkpoints.
  SQLite schema 3 binds job IDs to projects and records events atomically.
  Restore from a pre-migration copy if an older client must be used.
- Show committed progress, task history, provider status and source checks.
  Pin database and directory handles on Windows. Link tests remain blocked.
- Add bounded JSONL transport and Windows Job Object shutdown checks with a
  synthetic worker. Live Codex is disabled pending cost and tool isolation.
  Add a separate 24-case routing evaluation and capability activation checks.

- Phase 2 adds explicit pause, cancellation and verified file/line resume.
  Preserve completed searches during migration. Store a revisioned cursor
  and event together. On interruption require the same project and query.
- Bind web queries to a single native confirmation. Add a local capability
  catalog, deterministic recommendations and a mock-only read-only transport
  contract. No live provider execution. Windows link tests remain blocked.

- Add a local research checkpoint per selected project. Reopen the latest
  committed matches with file hashes and line numbers, reject stale writers,
  and flag incomplete scans and changed sources. The snapshot excludes query
  text and excerpts. Use `--no-research-tasks` to disable this view and IPC.
  Windows link protection remains unverified in the restricted test environment.

- Add optional Python CLI and MCP search coverage and a classic browser warning.
- Reduce BM25 memory usage by retaining only query term counts, while keeping
  full document lengths and the entire corpus in the normalization calculation.
- Expose lexical coverage in hybrid search and benchmark reports.
- Reconstruct semantic excerpts from verified sources and protect concurrent
  index updates when documents change or move during embedding.
- Add keyboard navigation and scrollbars to the classic file browser.
- Check active durability runs without writing reports and reproduce
  the BM25 memory measurement with synthetic input.

- Report installed release sizes and rollback versions with the Storage action.
- Cross-check packaged file sizes and hashes after installation.
- Measure repeated warm responses separately from cold startup and retries.
  Start Ollama outside the installation directory to avoid Windows folder locks.
- Reuse Python symbol results across large scans and flag incomplete enumeration.

- Extend durability cycles to check task changes and chat prompt assembly.
  Validate memory sample coverage and gaps in the completion report.
- Expose search limits in Studio and via search-status and ranked-status.

- Show when file search stops at its scan or result limit. Existing CLI
  search output remains compatible.

- Keep matches inside long excerpts when normalization changes text length.
  Reuse a per-search buffer and skip redundant Unicode normalization.
- Reject duplicate checkpoint fields and ambiguous source aliases. Match
  Python and Studio review order and distinguish missing from invalid text.
  Older handoffs with private or unsupported sources require new selections.
- Recheck directory and reparse attributes on open Windows file handles.

- Switch to the selected project's chat from search or handoff without
  losing the previous draft. Show the active chat scope and nonempty
  conversation count when preparing a Studio backup.
- Keep UTF-16 pairs intact in excerpts, prompts and vault drafts. Enforce
  the chat archive length limit when saving a recovery draft.
- Check cancellation during model selection and streaming in the packaged
  WebView2 app. Measure startup and project switching in offline self-tests.
- Validate Studio durability cycles and optional Windows working set samples
  with the local soak report tool.

- Separate queue timeouts, user cancellation and worker lock failures.
  Failed lock attempts no longer leave a job marked as queued.
- Record cancellation during device selection before marking a job
  as running. Release the worker for the next request.
- Check model residency after acquiring the worker for chat and embeddings.
  The cancellation fixture now checks actual queue events, request order
  and the terminal state of both jobs.

- Show when a chat is waiting for the shared worker. Report lock wait
  separately for the initial request and retry. Ignore stale queue events.
- Python handoff reviews now report each source state and continue after
  an unreadable file. Missing and unavailable files still require review.

- Distinguish missing task sources (`missing`) from unreadable ones
  (`unavailable`) in Studio and CLI reviews. Both require review.
- Add optional cold/warm comparisons and real-model cancellation trials
  to the local WebView2 verifier. Check the active archived draft on retry.

- Report first visible text and completion latency in Studio's live WebView2
  self-test. The local cancellation fixture also reports UI cancellation
  and retry latency. Ignore late completion events from the previous request
  in the test observer. No prompt or response text is logged.

- Added local task checkpoint saving and review in Studio and the CLI.
  Compare up to five text file hashes while keeping source contents out of
  the record. Reviewed tasks always start with external sharing disabled.

- Project archives reopen in separate chat areas. General archives from
  0.1 remain readable. New project archives require this preview or later.
- Isolated chat attachments and handoff forms across project switches.
  Clear stale reviews when inputs change and explain local routing choices.
- Improved Windows search enumeration and long-path handling. Added a test
  inventory check and Python/Rust handoff comparisons.

- Added separate local Markdown vaults and search for each selected project,
  isolated editor drafts and optional Windows-protected project bookmarks.
  Reject stale folder selections when the underlying directory is replaced.
- Added a synthetic Turkish CLI search benchmark and bounded WebView2
  self-tests that can run without a live Ollama service.

- Added version checks for the desktop, CLI and installed Studio package.
  CI now runs isolated packaging and WebView2 checks.
- Added side-by-side local Studio installations, integrity checks and rollback.
- Added a journal recovery preview and separate plain text copies for missing,
  partially written or externally edited files. The original project stays intact.
- Wait for pending draft saves before exiting and keep recovered drafts
  available when a previously selected vault is missing.

- Added an offline Studio build verifier with an explicit source list,
  synthetic fixture checks, package checksum and per-file source hashes.

- Added Windows-protected chat archives with drafts, active chat selection,
  duplicate detection and a save option on close. Sidebar search now previews
  matching messages and drafts.

- Added a local Markdown vault for decisions, tasks, notes, source capture
  and session summaries. Completion receipts bind to the reviewed task.
- Added vault-only backup and restore, filtered CLI reads and explicit capture.
- Ported Python behavior checks to Rust integration tests and added a Windows
  CI job for Rust and cross-language compatibility.
- Fixed agent preference selection and secret checks across handoff fields.

- Shared the Rust chat, local retrieval, SQLite notes and agent handoff logic
  between the Windows desktop and command-line applications.
- Added Rust read-only MCP tools, model routing, checkpoint creation and
  comparison, note backup and restore, semantic indexing and hybrid search.
- Added synthetic cross-language compatibility checks in scripts/verify_rust.py.

- Added an independent Rust desktop chat client with Turkish light and dark themes,
  local Ollama streaming, in-memory conversation search, text attachments,
  version 1 session import and export, and Markdown export.

- Added optional thinking mode to local chat, desktop and smoke commands.
- Measured first visible text separately from total response latency in model benchmarks.
- Strengthened live checks for structured replies, research plans, answers and embeddings.

- Added checksums to new batch recovery journals and kept version 1 recovery support.
- Added read-only recovery counts with `checkpoint pending --summary`.
- Added 30 interruption scenarios, recovery counter checks and optional sampling gap limits.

- Added numbered file selection to batch edits, checkpoint restores and journal recovery.
- Extended recovery checks to preserve unrelated edits made after a checkpoint.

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

## Yerel geliştirme — 18 Aralık 2026

- Studio ve CLI için sınırlı kod sembol haritası ve olası kullanım araması eklendi.
- Aynı başlıklı kararlar kayıttan önce incelemeye sunuluyor.
- Eksik taramayla anlamsal dizin oluşturulması engellendi.

## Local validation and Python navigation

- Added bounded Python symbol search to the CLI and read-only MCP server.
- Kept truncation counts stable across semantic index refreshes.
- Added a completion watcher for Studio durability reports.
- Excluded build output and private key aliases from automatic retrieval.
