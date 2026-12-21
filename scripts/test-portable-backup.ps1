$ErrorActionPreference='Stop'
$base=New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot "../dist/portable-$([guid]::NewGuid())") -Force
$p=ConvertTo-SecureString ([guid]::NewGuid().ToString()) -AsPlainText -Force
$script=Join-Path $PSScriptRoot portable-backup.ps1
$src="$base/src.json"
$enc="$base/data.ehportable"
$dst="$base/restored.json"
'{"text":"İstanbul"}' | Set-Content -LiteralPath $src
& $script Protect $src $enc $p
& $script Restore $enc $dst $p
if ((Get-FileHash $src).Hash -ne (Get-FileHash $dst).Hash) {throw 'Round trip failed'}
function Assert-Refused([string]$Target,[Security.SecureString]$Secret) {
    try { & $script Restore $enc $Target $Secret } catch { return }
    throw 'Expected rejection'
}
Assert-Refused $dst $p
Assert-Refused "$base/wrong.json" (ConvertTo-SecureString ([guid]::NewGuid().ToString()) -AsPlainText -Force)
$raw=[IO.File]::ReadAllBytes($enc)
$raw[-1]=$raw[-1] -bxor 1
[IO.File]::WriteAllBytes($enc,$raw)
Assert-Refused "$base/tamper.json" $p
if ((Test-Path "$base/tamper.json") -or (Test-Path "$base/wrong.json")) {throw 'Invalid output'}
'Portable checks passed'
