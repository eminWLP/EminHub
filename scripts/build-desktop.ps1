param([switch]$Offline, [switch]$Preview)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Manifest = Join-Path $Root 'desktop\Cargo.toml'
$Target = Join-Path $Root 'desktop\target'
$Options = @('--locked','--manifest-path',$Manifest,'--target-dir',$Target)
if ($Offline) { $Options += '--offline' }
& cargo test @Options
if ($LASTEXITCODE -ne 0) { throw 'Rust tests failed.' }
& cargo build --release @Options
if ($LASTEXITCODE -ne 0) { throw 'Release build failed.' }
$Out = Join-Path $Root 'dist\EminHub-Rust'
if ($Preview) { $Out = Join-Path $Root 'dist\EminHub-Studio' }
New-Item -ItemType Directory -Path $Out -Force | Out-Null
$Exe = Join-Path $Out 'EminHub.exe'
$Source = Join-Path $Target 'release\EminHub.exe'
$Dll = Join-Path $Out 'WebView2Loader.dll'
if ((rustc -vV) -contains 'host: x86_64-pc-windows-gnu') {
    $Candidates = @(Get-ChildItem -Path (Join-Path $Target 'release\build\webview2-com-sys*\*\out\x64\WebView2Loader.dll'),(Join-Path $Target 'release\build\webview2-com-sys-*\out\x64\WebView2Loader.dll') -File -ErrorAction SilentlyContinue)
    if (!$Candidates.Count) { throw 'WebView2 x64 loader missing.' }
    if (@($Candidates | Get-FileHash | Select-Object -ExpandProperty Hash -Unique).Count -gt 1) { throw 'Multiple loader versions in target directory.' }
    Copy-Item -LiteralPath $Candidates[0].FullName -Destination $Dll
}
Copy-Item -LiteralPath $Source -Destination $Exe
Copy-Item -LiteralPath (Join-Path $Target 'release\eminhub-cli.exe') -Destination (Join-Path $Out 'eminhub-cli.exe')
function Test-StudioWindow([string]$Arguments) {
    Write-Host "Checking WebView2 window $Arguments"
    $info = [Diagnostics.ProcessStartInfo]::new($Exe, "$Arguments --timings")
    $info.UseShellExecute = $false
    $info.RedirectStandardOutput = $true
    $info.CreateNoWindow = $true
    $info.WindowStyle = [Diagnostics.ProcessWindowStyle]::Hidden
    $info.WorkingDirectory = $Out
    $process = [Diagnostics.Process]::Start($info)
    try {
        $report = $process.StandardOutput.ReadToEndAsync()
        if (!$process.WaitForExit(40000)) {
            $process.Kill()
            throw "WebView2 timed out ($Arguments)."
        }
        Write-Host $report.Result.Trim()
        if ($process.ExitCode -ne 0) { throw "WebView2 failed ($Arguments, exit $($process.ExitCode))." }
    } finally { $process.Dispose() }
}
Test-StudioWindow '--board-test'
Test-StudioWindow '--board-test --compact'
Test-StudioWindow '--self-test'
Test-StudioWindow '--self-test --compact'
Get-FileHash -LiteralPath $Exe

if ($Preview) { & "$PSScriptRoot/package-studio.ps1" -Folder $Out -Gnu:((rustc -vV) -contains "host: x86_64-pc-windows-gnu") }
