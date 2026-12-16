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
$ManifestPath = Join-Path $PSScriptRoot 'checksums.json'
if (!(Test-Path -LiteralPath $ManifestPath -PathType Leaf)) { throw 'Missing checksum manifest.' }
$Manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
foreach ($Name in @('eminhub.pyz', 'start.cmd', 'install.ps1', 'launch-installed.ps1')) {
    $Expected = $Manifest.$Name
    $File = Join-Path $PSScriptRoot $Name
    if ($Expected -notmatch '^[0-9a-fA-F]{64}$' -or !(Test-Path -LiteralPath $File -PathType Leaf)) {
        throw "Invalid checksum entry: $Name"
    }
    $Hasher = [Security.Cryptography.SHA256]::Create()
    $Stream = [IO.File]::OpenRead($File)
    try {
        $Actual = [BitConverter]::ToString($Hasher.ComputeHash($Stream)).Replace('-', '')
    } finally {
        $Stream.Dispose()
        $Hasher.Dispose()
    }
    if ($Actual -ne $Expected) { throw "Checksum mismatch: $Name" }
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
$EncodedExecutable = & $Python.Source @PythonArgs -c "import sys,base64; print(base64.b64encode(sys.executable.encode('utf-8')).decode('ascii'))"
if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve the Python executable.' }
$Executable = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($EncodedExecutable))
if (!(Test-Path -LiteralPath $Executable -PathType Leaf)) {
    throw 'Cannot resolve the Python executable.'
}
$Target = [IO.Path]::GetFullPath($InstallDirectory)
if ((Test-Path -LiteralPath $Target) -and !$Force) {
    throw 'Install directory already exists. Use -Force to update application files.'
}
New-Item -ItemType Directory -Path $Target -Force | Out-Null
foreach ($Name in @('eminhub.pyz', 'start.cmd', 'launch-installed.ps1')) {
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
[IO.File]::WriteAllText((Join-Path $Target 'python-path.txt'), [string]$Executable, [Text.Encoding]::UTF8)
Write-Output "Installed. Run $Target\start.cmd"
