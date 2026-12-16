$ErrorActionPreference = 'Stop'
$PythonPath = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'python-path.txt'), [Text.Encoding]::UTF8).Trim()
if (!(Test-Path -LiteralPath $PythonPath -PathType Leaf)) {
    throw 'The configured Python executable is missing. Reinstall with -PythonPath.'
}
$Archive = Join-Path $PSScriptRoot 'eminhub.pyz'
if ($args.Count -eq 0) {
    & $PythonPath $Archive launch
} else {
    & $PythonPath $Archive @args
}
exit $LASTEXITCODE
