$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonPath = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonPath)) {
    throw "Create the virtual environment and install EminHub first. See README.md."
}
& $PythonPath -m eminhub gui
exit $LASTEXITCODE
