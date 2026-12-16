param(
    [string]$InstallDirectory = (Join-Path $env:LOCALAPPDATA 'EminHub\app'),
    [string]$PythonPath,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Windows is required.' }
$Archive = Join-Path $PSScriptRoot 'eminhub.pyz'
$Launcher = Join-Path $PSScriptRoot 'start.cmd'
if (!(Test-Path -LiteralPath $Archive -PathType Leaf) -or
    !(Test-Path -LiteralPath $Launcher -PathType Leaf)) {
    throw 'Extract the complete EminHub ZIP before installing.'
}
$Python = Get-Command py -ErrorAction SilentlyContinue
$PythonArgs = @('-3')
if ($PythonPath) {
    $Python = Get-Command $PythonPath -ErrorAction Stop
    $PythonArgs = @()
}
if (!$Python) {
    $Python = Get-Command python -ErrorAction SilentlyContinue
    $PythonArgs = @()
}
if (!$Python -or $Python.Source -like '*\WindowsApps\python*.exe') {
    throw 'Python 3.11 or newer with Tkinter is required. Supply -PythonPath if needed.'
}
& $Python.Source @PythonArgs -c 'import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 11) else 1)'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 or newer with Tkinter is required.' }
$Target = [IO.Path]::GetFullPath($InstallDirectory)
if ((Test-Path -LiteralPath $Target) -and !$Force) {
    throw 'Install directory already exists. Use -Force to update application files.'
}
New-Item -ItemType Directory -Path $Target -Force | Out-Null
foreach ($Name in @('eminhub.pyz', 'start.cmd')) {
    $Destination = Join-Path $Target $Name
    $Temporary = Join-Path $Target ([IO.Path]::GetRandomFileName())
    try {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $Name) -Destination $Temporary
        if (Test-Path -LiteralPath $Destination) {
            [IO.File]::Replace($Temporary, $Destination, [System.Management.Automation.Language.NullString]::Value)
        } else {
            [IO.File]::Move($Temporary, $Destination)
        }
    } finally {
        if (Test-Path -LiteralPath $Temporary) { Remove-Item -LiteralPath $Temporary }
    }
}
Write-Output "Installed. Run $Target\start.cmd"
