# Assets

Run `python -m eminhub clone tool-run --name asset-verify --strict --approve`
from the repository root to check a delivery. Strict mode requires a nonempty
manifest, matching SHA-256 hashes and exact filenames for every direct entry in
`assets/files`. Subdirectories count as unregistered. The report lists their
names without inspecting their contents. Keep reports local if filenames are
private. The check never adds files to the manifest.

Add `--media-info` for trusted media to require a readable stream from ffprobe
in strict mode. Without strict mode, media errors are informational and only
listed files are checked. Each filename and identifier must be unique.
The standalone `python tools/asset_verify.py --strict` uses the same checks.

Keep reusable templates and asset references here. Store private or large media outside Git. Record identifier, filename, checksum and optional location in manifest.json. Never store credentials or signed URLs. Cloud storage is optional and may have quotas.
