param(
    [ValidateSet("gui", "doctor", "status")]
    [string]$Mode = "gui"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VirtualPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$Archive = Join-Path $ProjectRoot "dist\eminhub.pyz"
$Arguments = @($Mode)
if ($Mode -eq "gui") {
    $Arguments = @("launch")
}

if (Test-Path -LiteralPath $VirtualPython) {
    & $VirtualPython -m eminhub @Arguments
    exit $LASTEXITCODE
}

$Python = Get-Command python -ErrorAction SilentlyContinue
$Launcher = Get-Command py -ErrorAction SilentlyContinue
$Uv = Get-Command uv -ErrorAction SilentlyContinue
$PreviousUvCache = $env:UV_CACHE_DIR
if ($Uv -and -not $env:UV_CACHE_DIR) {
    $env:UV_CACHE_DIR = Join-Path $env:TEMP "eminhub-uv-cache"
}
if ($Python -and $Python.Source -like '*\WindowsApps\python*.exe') {
    $Python = $null
}

if (Test-Path -LiteralPath $Archive) {
    if ($Python) {
        & $Python.Source $Archive @Arguments
    } elseif ($Launcher) {
        & $Launcher.Source -3 $Archive @Arguments
    } elseif ($Uv) {
        & $Uv.Source run --no-project --python 3.12 python $Archive @Arguments
    } else {
        throw "Python 3.11+ is required to run dist\eminhub.pyz."
    }
    $Result = $LASTEXITCODE
    $env:UV_CACHE_DIR = $PreviousUvCache
    exit $Result
}

if ($Python -or $Launcher -or $Uv) {
    $PreviousPythonPath = $env:PYTHONPATH
    try {
        $env:PYTHONPATH = Join-Path $ProjectRoot "src"
        if ($Python) {
            & $Python.Source -m eminhub @Arguments
        } else {
            if ($Launcher) {
                & $Launcher.Source -3 -m eminhub @Arguments
            } else {
                & $Uv.Source run --no-project --python 3.12 python -m eminhub @Arguments
            }
        }
        $Result = $LASTEXITCODE
    } finally {
        $env:PYTHONPATH = $PreviousPythonPath
        $env:UV_CACHE_DIR = $PreviousUvCache
    }
    exit $Result
}

throw "Install Python 3.11+ or create .venv. See README.md."
