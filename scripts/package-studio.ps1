param([Parameter(Mandatory)][string]$Folder,[switch]$Gnu)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$root=Split-Path -Parent $PSScriptRoot
$paths=@("$Folder\EminHub.exe","$Folder\eminhub-cli.exe","$root\desktop\README.md")
if($Gnu){$paths+="$Folder\WebView2Loader.dll"}
$zip="$root\dist\EminHub-Studio-Windows-x64.zip"
$temp="$zip.$([guid]::NewGuid()).zip"
Compress-Archive -LiteralPath $paths -DestinationPath $temp
$archive=[IO.Compression.ZipFile]::OpenRead($temp)
try {
    if($archive.Entries.Count -ne $paths.Count){throw 'Archive entry count mismatch'}
    foreach($path in $paths){
        $entry=$archive.GetEntry([IO.Path]::GetFileName($path))
        if(!$entry -or !$entry.Length){throw "Missing file $path"}
        $stream=$entry.Open()
        try{$hash=(Get-FileHash -InputStream $stream).Hash}finally{$stream.Dispose()}
        if($hash -ne (Get-FileHash -LiteralPath $path).Hash){throw "Archive mismatch $path"}
    }
}finally{$archive.Dispose()}
if([IO.File]::Exists($zip)){[IO.File]::Replace($temp,$zip,"$zip.$([guid]::NewGuid()).previous")}else{[IO.File]::Move($temp,$zip)}
"$((Get-FileHash -LiteralPath $zip).Hash)  $([IO.Path]::GetFileName($zip))" | Set-Content -Encoding ascii "$zip.sha256"
