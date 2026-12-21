# Windows PowerShell 5.1+ or pwsh. Keep releases separate from the user data directory.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Install','Rollback','Status','Launch','Storage')][string]$Action,
    [string]$Package,
    [string]$Sha256,
    [string]$Root = (Join-Path $env:LOCALAPPDATA 'EminHub\StudioReleases')
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.IO.Compression.FileSystem
$Root=[IO.Path]::GetFullPath($Root)
$stateFile=Join-Path $Root 'active.json'
$required=@('EminHub.exe','eminhub-cli.exe','README.md')
$allowed=$required+@('WebView2Loader.dll')

function Assert-StudioEntryNames([string[]]$Names) {
    if ($Names.Count -lt 3 -or $Names.Count -gt 4) { throw 'Unexpected file count.' }
    foreach ($item in $required) {
        if ($Names -cnotcontains $item) { throw "Missing $item" }
    }
    foreach ($item in $Names) {
        if ($allowed -cnotcontains $item -or @($Names | Where-Object { $_ -eq $item }).Count -ne 1) {
            throw 'Invalid or duplicate Studio entry.'
        }
    }
}
function Assert-StudioPath([string]$File) {
    if (([IO.File]::GetAttributes($File) -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Linked release paths are not allowed.'
    }
}
function Test-StudioRelease($Release) {
    if ($Release.id -cnotmatch '^release-[a-f0-9]{32}$') { throw 'Invalid release identifier.' }
    $dir=Join-Path $Root $Release.id
    Assert-StudioPath $dir
    $names=@($Release.files.PSObject.Properties.Name)
    Assert-StudioEntryNames $names
    $entries=@([IO.Directory]::GetFileSystemEntries($dir))
    if ($entries.Count -ne $names.Count) { throw 'Unexpected release contents.' }
    foreach ($name in $names) {
        $path=Join-Path $dir $name
        Assert-StudioPath $path
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $Release.files.$name) {
            throw "Release verification failed for $name"
        }
    }
    return $dir
}
function Save-StudioState($Current,$Previous) {
    $json=[ordered]@{current=$Current;previous=$Previous} | ConvertTo-Json -Depth 5
    $tmp=Join-Path $Root ("pending-"+[guid]::NewGuid().ToString('N')+".json")
    $bytes=[Text.Encoding]::UTF8.GetBytes($json)
    $file=[IO.File]::Open($tmp,'CreateNew','Write','None')
    try { $file.Write($bytes,0,$bytes.Length); $file.Flush($true) } finally { $file.Dispose() }
    if ([IO.File]::Exists($stateFile)) {
        $history=Join-Path $Root ("history-"+[guid]::NewGuid().ToString('N')+".json")
        [IO.File]::Replace($tmp,$stateFile,$history)
    } else { [IO.File]::Move($tmp,$stateFile) }
}
function Install-StudioPackage {
    if (!$Package -or $Sha256 -notmatch '^[a-fA-F0-9]{64}$') { throw 'Supply a trusted package and SHA-256.' }
    $stream=[IO.File]::Open([IO.Path]::GetFullPath($Package),'Open','Read','Read')
    try {
        if ($stream.Length -gt 128MB) {throw 'Package too large.'}
        if ((Get-FileHash -InputStream $stream -Algorithm SHA256).Hash -ne $Sha256) { throw 'Package checksum mismatch.' }
        $stream.Position=0
        $zip=[IO.Compression.ZipArchive]::new($stream,[IO.Compression.ZipArchiveMode]::Read,$true)
        try {
            Assert-StudioEntryNames @($zip.Entries | ForEach-Object { $_.FullName })
            foreach ($entry in $zip.Entries) {
                if ($entry.Length -lt 1 -or $entry.Length -gt 64MB) {throw 'Invalid entry length.'}
            }
            $id='release-'+[guid]::NewGuid().ToString('N')
            $folder=Join-Path $Root $id
            New-Item -ItemType Directory -Path $folder -ErrorAction Stop | Out-Null
            $files=[ordered]@{}
            foreach ($entry in $zip.Entries) {
                $path=Join-Path $folder $entry.FullName
                $inputStream=$entry.Open()
                try {
                    $outputStream=[IO.File]::Open($path,'CreateNew','Write','None')
                    try {
                        $buffer=New-Object byte[] 65536
                        $total=0
                        while (($read=$inputStream.Read($buffer,0,$buffer.Length)) -gt 0) {
                            $total+=$read
                            if ($total -gt $entry.Length) {throw 'Oversized archive entry.'}
                            $outputStream.Write($buffer,0,$read)
                        }
                        if ($total -ne $entry.Length) {throw 'Incomplete archive entry.'}
                        $outputStream.Flush($true)
                    } finally {$outputStream.Dispose()}
                } finally {$inputStream.Dispose()}
                $files[$entry.FullName]=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
            }
        } finally {$zip.Dispose()}
    } finally {$stream.Dispose()}
    return [pscustomobject]@{id=$id;sha256=$Sha256;files=[pscustomobject]$files}
}
if ($Action -eq 'Install') { [IO.Directory]::CreateDirectory($Root) | Out-Null }
Assert-StudioPath $Root
$lock=Join-Path $Root 'studio.lock'
if ([IO.File]::Exists($lock)) { Assert-StudioPath $lock }
$guard=[IO.File]::Open($lock,'OpenOrCreate','ReadWrite','None')
try {
    $state=$null
    if ([IO.File]::Exists($stateFile)) {
        Assert-StudioPath $stateFile
        $state=[IO.File]::ReadAllText($stateFile) | ConvertFrom-Json
    } elseif ($Action -ne 'Install') { throw 'Studio has not been installed.' }
    if ($Action -eq 'Storage') {
        $rows = @()
        $bytes = [long]0
        $other = [long]0
        foreach ($folder in [IO.Directory]::EnumerateDirectories($Root)) {
            $name = [IO.Path]::GetFileName($folder)
            if ($name -cnotmatch '^release-[a-f0-9]{32}$') { continue }
            Assert-StudioPath $folder
            $role = 'unreferenced'
            if ($name -ceq $state.current.id) { $role = 'current' }
            elseif ($state.previous -and $name -ceq $state.previous.id) { $role = 'previous' }
            $size = [long]0
            $count = 0
            foreach ($file in [IO.Directory]::EnumerateFiles($folder)) {
                if ($allowed -cnotcontains [IO.Path]::GetFileName($file)) { continue }
                Assert-StudioPath $file
                $size += [IO.FileInfo]::new($file).Length
                $count++
            }
            $bytes += $size
            if ($role -eq 'unreferenced') { $other += $size }
            $rows += [pscustomobject]@{id=$name;role=$role;bytes=$size;files=$count}
        }
        [pscustomobject]@{releaseBytes=$bytes;unreferencedBytes=$other;releases=$rows} |
            ConvertTo-Json -Depth 4
        return
    }
    if ($Action -eq 'Rollback') {
        if (!$state.previous) { throw 'No previous installation.' }
        $path=Test-StudioRelease $state.previous
        Save-StudioState $state.previous $state.current
    } elseif ($Action -eq 'Install') {
        $previous=$null
        if ($state) {
            $previous=$state.current
            $null=Test-StudioRelease $previous
            if ($previous.sha256 -eq $Sha256) {throw 'This package is already active.'}
        }
        $new=Install-StudioPackage
        $path=Test-StudioRelease $new
        Save-StudioState $new $previous
    } else {
        $path=Test-StudioRelease $state.current
        if ($Action -eq 'Launch') {
            Start-Process -FilePath (Join-Path $path 'EminHub.exe') -WorkingDirectory $path
        }
    }
    Write-Output $path
} finally { $guard.Dispose() }
