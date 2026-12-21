#requires -Version 7.4
param(
    [Parameter(Mandatory)][ValidateSet('Protect','Restore')] [string]$Action,
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Destination,
    [Security.SecureString]$Passphrase
)
$ErrorActionPreference = 'Stop'
$repeat = $null
$aes = $null
$key = $null
$second = $null
$encrypt = $Action -eq 'Protect'
$src = Get-Item -LiteralPath $Source
$dst = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
$from, $to = if ($encrypt) { '.json', '.ehportable' } else { '.ehportable', '.json' }
if ($src.Extension -ne $from -or [IO.Path]::GetExtension($dst) -ne $to -or
    $src.PSIsContainer -or $src.LinkType -or (Test-Path -LiteralPath $dst)) {
    throw "Select a regular $from file and a new $to destination."
}
$header = [Text.Encoding]::ASCII.GetBytes("EHP1")
$stream = [IO.File]::OpenRead($src.FullName)
try {
    if ($stream.Length -lt 1 -or $stream.Length -gt 128MB + 48) { throw 'Invalid input size' }
    $data = [byte[]]::new($stream.Length)
    $stream.ReadExactly($data,0,$data.Length)
} finally { $stream.Dispose() }
if (!$Passphrase) {
    $Passphrase = Read-Host 'Backup passphrase (12+ characters)' -AsSecureString
    if ($encrypt) { $repeat = Read-Host 'Repeat passphrase' -AsSecureString }
}
if ($Passphrase.Length -lt 12) { throw 'Use at least 12 characters' }
function Get-PortableKey([Security.SecureString]$Secret, [byte[]]$Salt) {
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
    $bytes = [byte[]]::new(2*$Secret.Length)
    try {
        [Runtime.InteropServices.Marshal]::Copy($ptr,$bytes,0,$bytes.Length)
        return ,([Security.Cryptography.Rfc2898DeriveBytes]::Pbkdf2($bytes,$Salt,600000,
            [Security.Cryptography.HashAlgorithmName]::SHA256,32))
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        [Array]::Clear($bytes)
    }
}
$salt = [byte[]]::new(16)
$nonce = [byte[]]::new(12)
$tag = [byte[]]::new(16)
if ($encrypt) {
    if ($data.Length -gt 128MB) { throw 'Archive too large' }
    [Security.Cryptography.RandomNumberGenerator]::Fill($salt)
    [Security.Cryptography.RandomNumberGenerator]::Fill($nonce)
    $plain = $data
    $cipher = [byte[]]::new($plain.Length)
} else {
    if ($data.Length -le 48 -or [Text.Encoding]::ASCII.GetString($data,0,4) -cne 'EHP1') {
        throw 'Unsupported archive'
    }
    [Array]::Copy($data,4,$salt,0,16)
    [Array]::Copy($data,20,$nonce,0,12)
    [Array]::Copy($data,32,$tag,0,16)
    $cipher = [byte[]]::new($data.Length-48)
    [Array]::Copy($data,48,$cipher,0,$cipher.Length)
    $plain = [byte[]]::new($cipher.Length)
}
try {
    $key = Get-PortableKey $Passphrase $salt
    if ($repeat) {
        $second = Get-PortableKey $repeat $salt
        if (![Security.Cryptography.CryptographicOperations]::FixedTimeEquals($key,$second)) {
            throw 'Passphrases differ'
        }
    }
    $aes = [Security.Cryptography.AesGcm]::new($key,16)
    if ($encrypt) { $aes.Encrypt($nonce,$plain,$cipher,$tag,$header) }
    else { $aes.Decrypt($nonce,$cipher,$tag,$plain,$header) }
    $stage = [IO.Path]::Combine([IO.Path]::GetDirectoryName($dst),[IO.Path]::GetRandomFileName())
    $out = [IO.File]::Open($stage,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try {
        if ($encrypt) {
            foreach ($chunk in @($header,$salt,$nonce,$tag,$cipher)) { $out.Write($chunk,0,$chunk.Length) }
        } else { $out.Write($plain,0,$plain.Length) }
        $out.Flush($true)
    } finally { $out.Dispose() }
    [IO.File]::Move($stage,$dst,$false)
} finally {
    if ($aes) { $aes.Dispose() }
    if ($key) { [Array]::Clear($key) }
    if ($second) { [Array]::Clear($second) }
    [Array]::Clear($plain)
}
