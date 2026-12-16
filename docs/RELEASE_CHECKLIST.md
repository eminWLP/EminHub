# Release verification

For 1.0.0, build and verify the bundle with
`python scripts/build_bundle.py` and
`python scripts/verify_bundle.py dist/eminhub-windows.zip --version 1.0.0`.
Record the printed SHA-256 alongside the source commit. Checksums detect
changes but do not authenticate the publisher.

Before updating, export notes and sessions to a separate folder and retain
the previous bundle. If an update fails, the installer attempts to restore
application files. If restoration fails, keep the reported staging folder
and restore from its previous files. Profiles and user data remain separate
from the application installation.

## Automated checks

1. Run `python -m unittest discover -s tests -v` with Python 3.11 or newer.
2. Build the ZIP with `python scripts/build_bundle.py`.
3. Confirm the GitHub Windows test matrix passes and download the bundle from
   the matching commit's Actions run.
4. Extract the complete ZIP into a new directory. Run `install.ps1` in
   PowerShell with a temporary `-InstallDirectory`. Repeat with `-Force` and
   confirm personal files remain intact.

## Target computer

1. Start Ollama and confirm the intended model appears in `ollama list`.
2. Run `start.cmd doctor --desktop` from the extracted bundle.
3. Run `start.cmd smoke --model MODEL_NAME`. Add `--embedding-model MODEL_NAME`
   when validating semantic search. These checks perform local inference.
4. Open `start.cmd`, send a message, save and reload a session, and review a
   change in a disposable workspace. Test refusal and restoration as well.
5. Evaluate retrieval on representative labeled documents. The included
   benchmark is synthetic and does not establish quality on personal data.

Record the commit, operating system, Python and Ollama versions, model names,
and results. Keep private prompts and workspace contents out of public reports.

## Outstanding evidence

Compare the implementation with the original specification when its contents
are available. Record unresolved requirements before declaring a release ready.
