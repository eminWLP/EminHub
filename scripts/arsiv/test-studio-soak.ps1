param([ValidateRange(1,7200)][int]$Seconds=7200)
$ErrorActionPreference='Stop'
$Root=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Out=New-Item -ItemType Directory -Path (Join-Path $Root ("dist/studio-soak-"+[guid]::NewGuid()))
Write-Host "Studio run: $($Out.FullName)"
$Build = & cargo test --manifest-path "$Root/desktop/Cargo.toml" --locked --offline --lib --no-run --message-format=json
if($LASTEXITCODE){throw 'Test build failed'}
$Runner=($Build | ConvertFrom-Json | Where-Object {$_.target.name -eq 'eminhub_desktop' -and $_.executable} | Select-Object -Last 1).executable
Copy-Item -LiteralPath $Runner -Destination "$Out/runner.exe"
$Hash=(Get-FileHash -LiteralPath "$Out/runner.exe" -Algorithm SHA256).Hash
$Previous=$env:EMINHUB_TEST_SECONDS
try {
    $env:EMINHUB_TEST_SECONDS=$Seconds
    $p=Start-Process -FilePath "$Out/runner.exe" -ArgumentList '--exact','model::durability' -WorkingDirectory $Out.FullName -RedirectStandardOutput "$Out/output.log" -RedirectStandardError "$Out/errors.log" -PassThru -WindowStyle Hidden
} finally {
    $env:EMINHUB_TEST_SECONDS=$Previous
}
try {
    while(!$p.WaitForExit(15000)){
        $p.Refresh()
        if(!$p.HasExited){
            $bytes=$p.WorkingSet64
            if($bytes -gt 0){
                "$([DateTime]::UtcNow.ToString('o')),$bytes" | Add-Content "$Out/memory.csv" -Encoding utf8
            }
        }
    }
    if ($p.ExitCode -ne 0) {throw 'Stress test failed'}
} finally {
    # Stop only the test process started by this script if sampling is interrupted.
    if (!$p.HasExited) {
        $p.Kill()
        $p.WaitForExit()
    }
    $p.Dispose()
}
if ((Get-FileHash -LiteralPath "$Out/runner.exe" -Algorithm SHA256).Hash -ne $Hash) {
    throw 'Runner changed during verification'
}
$rows=@(Get-Content "$Out/studio-soak.jsonl" | ConvertFrom-Json)
if(!$rows.Count -or $rows[-1].elapsed_s -lt $Seconds){throw 'Incomplete run'}
$summary=[ordered]@{
    runner_sha256=$Hash
    log_sha256=(Get-FileHash -LiteralPath "$Out/studio-soak.jsonl" -Algorithm SHA256).Hash
    target_seconds=$Seconds
    elapsed_s=$rows[-1].elapsed_s
    cycles=$rows.Count
    exit_code=0
}
if(Test-Path -LiteralPath "$Out/memory.csv"){
    $summary.memory_sha256=(Get-FileHash -LiteralPath "$Out/memory.csv" -Algorithm SHA256).Hash
}
$summary | ConvertTo-Json | Set-Content -LiteralPath "$Out/completion.json" -Encoding utf8
[pscustomobject]$summary
