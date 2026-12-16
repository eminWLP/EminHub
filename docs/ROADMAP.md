# Roadmap

## Milestone 0: foundation

- [x] Initial repository and project direction
- [x] Python package skeleton and local Ollama status command
- [x] Initial security baseline
- [ ] Confirm requirements against the maintained project specification
- [ ] Add architecture decision records and development guide

## Milestone 1: local assistant core

- Ollama client with bounded requests, timeouts, and clear errors
- Provider interface isolated from application logic
- CLI chat loop with explicit model selection
- No tool execution or file mutation

## Milestone 2: reviewed workspace proposals

- Read-only access limited to user-selected roots
- Patch proposals with visible diffs
- Explicit approval and safe apply path
- Audit events without storing sensitive content

## Milestone 3: interfaces and knowledge sources

- GUI after core workflows stabilize
- Optional read-only Obsidian integration
- Search and retrieval quality evaluated on local data

Milestones are gates: security and usability decisions should be reviewed before enabling higher-impact capabilities.
