# Security baseline

EminHub is a local-first application. Local execution does not remove security risk: local files and model output are untrusted inputs.

## Windows Studio project handoff

The optional free_ai module accepts a single reviewed message, uses Windows
HTTPS to openrouter.ai/api/v1/chat/completions, disables redirects and fixes
the model to openrouter/free. The Windows prompt must be confirmed separately.
The service can route to different providers. Never send private data.
Credentials exist in process memory during a request. Avoid sharing process
dumps. Neither keys nor raw error responses are written to the journal.
Selected task evidence and source excerpts may contain sensitive information.
Inspect the full preview. Markdown and backups are plaintext. DPAPI covers
the opt-in recovery copy only. Backup integrity checks do not authenticate origin.

## Initial boundaries

- Bind local services to loopback by default.
- Never execute model-generated commands or code automatically.
- Treat model output as suggestions. File changes require explicit user review and approval.
- Keep connected knowledge sources read-only in the initial milestone.
- Do not store credentials in the repository; do not log prompts or file contents by default.
- Apply strict timeouts and bounded response sizes to local model calls.

## File access

Any future workspace access must resolve requested paths against an explicitly selected root, reject traversal and symlinks escaping that root, and show a diff before writes. Approval must apply to the exact proposed diff; changes after approval require renewed approval.

## Threat model to refine

Threats include prompt injection in files, malicious or malformed model output, accidental data disclosure, unsafe path handling, and local network exposure. The architecture document should refine mitigations before enabling file-writing tools.

The optional semantic index contains file excerpts and embedding vectors in a
plain SQLite database. Place it outside the selected workspace and protect its
directory as you would the source files. Search checks that a source file has
not changed before returning an indexed excerpt. Review each proposed local
research read before allowing the assistant to access selected files or notes.
When optional SearxNG search is configured, the local server can forward an
approved query to external search engines. The research plan displays each
web query before execution. The SearxNG address itself is restricted to loopback.

## Remaining filesystem risk

Workspace paths are checked before reads and writes. Another local process
with permission to modify the same directories could replace a path between
the check and the operating system call. Avoid selecting a workspace that an
untrusted local process can alter concurrently. This limitation is not solved
by the content hash check alone.
Windows device names and components ending in a dot or space are rejected.
# Distribution integrity

The Windows ZIP includes SHA-256 checksums for the application archive, launcher
and installer. The installer checks these before copying files. The manifest
is unsigned and cannot establish publisher authenticity. Obtain packages from
the trusted GitHub Actions run and verify the source before executing scripts.
# Workspace and session concurrency

On Windows, reviewed writes hold directory handles without delete sharing and
verify their final paths. Reads verify the opened file handle path. The app
also checks source hashes before writing. These checks reduce path substitution
risks. Other processes can still modify a file between the final hash check
and replacement. Non-Windows directory locking is not implemented.

Autosave detects changes to the saved session before replacing it. This is an
optimistic check for external programs. Cooperating EminHub autosaves also
lock a persistent `.lock` sidecar while checking and writing. Other programs
can still modify the session. Keep backups for important conversations and files.

# Studio WebView messages

Studio accepts native commands only from the embedded `about:blank` document.
Messages larger than 128 MiB are rejected before JSON parsing. Navigation and
new windows are restricted separately. The size limit matches the archive
limit and does not replace validation inside each command handler.

The origin check follows the [Microsoft WebView2 security guidance](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/security).
