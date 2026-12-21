# Digital clone workspace
Codex and Antigravity use the shared root AGENTS.md. Read skills/<name>/SKILL.md explicitly. Native skill discovery may require a platform-specific location. This repository keeps one canonical copy under skills/ because the current environment protects .agents/.

## Local commands
Set PYTHONPATH=src in PowerShell, then run:

```powershell
python -m eminhub clone audit
python -m eminhub clone memory --topic example --rule "Use local tools" --reason "Control costs" --application "Review dependencies"
python -m eminhub clone export --output C:\Private\clone.zip
python -m eminhub clone export --output C:\Private\clone.zip --approve
python -m eminhub clone import --source C:\Private\clone.zip --destination C:\Private\restored --approve
python -m eminhub clone sync-preview
```

Without --approve, memory and export show previews. Review all included files before exporting. Export uses an allowlist and a heuristic secret scan. The scan cannot guarantee absence of secrets. Imports never overwrite an existing directory. Archives contain plaintext and checksums do not authenticate publishers.

## Privacy and portability
Keep personal data in a private repository or outside Git. Review asset references manually. Git status is local only. Push and cloud uploads remain manual. Free external services may impose quotas. Models share the same instructions but can produce different answers.

## Agents
Use a separate workspaces/<agent> directory for outputs. Preserve shared assets. Text skills are portable instructions; native automatic discovery depends on the agent version and configuration.

## Additional commands

```powershell
python -m eminhub clone context --topic preferences --skill development
python -m eminhub clone tools
python -m eminhub clone tool-run --name contract-audit --approve
python -m eminhub clone workspace --name codex --approve
python -m eminhub clone sync-preview
```

The context command prints selected files for manual use in other models.
In terminal chat, use `/clone {"topics":["preferences"],"skills":["development"]}` to attach the same context to the next message. Review it before sending.

Git sync preview inspects the configured local upstream reference. Refresh that reference manually before relying on it. Inspect the remote URL separately and compare its destination fingerprint. It does not contact the remote. After reviewing outgoing commits, a clean working tree and the destination, use `clone sync-push --expected-head SHA --expected-destination DESTINATION_SHA256 --approve` to push the reviewed commit. No automatic commits, force pushes, uploads or cloud integrations occur. The secret scanner is heuristic. Review history and remote configuration manually.

The tool catalog lists the built-in read-only audit. New scripts require code review and an explicit implementation before they can be run through the catalog. Repeated work should be proposed for scripting after its third occurrence.

Private memory topics and agent outputs are ignored by default. The memory index itself can reveal topic names, so review it before publishing. Use a private repository for personal information.

## Verification and limits

Run `clone repeat --task report --approve` to record a local mechanical task occurrence. On the third occurrence the command suggests a reusable script. Scripts require review before registration.

The standalone `tools/contract_audit.py` works with Python's standard library in an exported workspace. The full application audit additionally checks for likely secrets.

The common skill files are stored under `skills/`. The current Windows environment denies writes to `.agents/`, so native Antigravity skill discovery has not been verified. Both agents can read the files through AGENTS.md. Native discovery can be enabled later by relocating the canonical skill directory to the supported location and updating references.

Cross-agent model behavior requires manual verification with Codex and Antigravity. Local contract tests verify file selection and transport. Actual cloud uploads and Git pushes require user authorization and were not performed.
