# Windows original-host compatibility fixture only. Never starts ETW or opens a live slot.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ReplayRoot,
    [Parameter(Mandatory)][string]$ScratchParent
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-PlainDirectory([string]$Path) {
    if (-not [IO.Path]::IsPathFullyQualified($Path)) { throw 'ABSOLUTE_PATH_REQUIRED' }
    $dir = Get-Item -LiteralPath $Path -ErrorAction Stop
    if ($dir -isnot [IO.DirectoryInfo]) { throw 'DIRECTORY_REQUIRED' }
    for ($p = $dir; $null -ne $p; $p = $p.Parent) {
        if ($p.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'DIRECTORY_ALIAS' }
    }
    return $dir.FullName
}
function Assert-LfPin([string]$Path,[string]$Digest) {
    $f = Get-Item -LiteralPath $Path -ErrorAction Stop
    if ($f -isnot [IO.FileInfo] -or $f.Length -gt 1048576 -or
        $f.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'BAD_FIXED_FILE' }
    $strict = [Text.UTF8Encoding]::new($false,$true)
    $lf = $strict.GetBytes($strict.GetString([IO.File]::ReadAllBytes($f.FullName)).Replace("`r`n","`n"))
    $actual = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($lf)).ToLowerInvariant()
    if ($actual -cne $Digest) { throw 'FIXED_FILE_DIGEST_MISMATCH' }
}
if (-not $IsWindows -or -not [Environment]::Is64BitProcess) { throw 'WINDOWS_X64_REQUIRED' }
$root=Get-PlainDirectory $ReplayRoot
$temp=Get-PlainDirectory $ScratchParent
$rb=[IO.Path]::TrimEndingDirectorySeparator($root)+'\'
$tb=[IO.Path]::TrimEndingDirectorySeparator($temp)+'\'
if ($rb.StartsWith($tb,[StringComparison]::OrdinalIgnoreCase) -or
    $tb.StartsWith($rb,[StringComparison]::OrdinalIgnoreCase)) { throw 'SCRATCH_MUST_BE_SEPARATE' }
$drive=[IO.DriveInfo]::new([IO.Path]::GetPathRoot($temp))
if ($drive.DriveType -ne [IO.DriveType]::Fixed -or $drive.DriveFormat -cne 'NTFS') {
    throw 'LOCAL_NTFS_SCRATCH_REQUIRED'
}
$replayHome=Get-PlainDirectory (Join-Path $root 'offline-replay')
$replay=Join-Path $replayHome 'replay.py'
$pack=Join-Path $replayHome 'candidate_pack_r16.py'
Assert-LfPin (Join-Path $replayHome 'sources.json') '0fbcaecd1493ca8607aac83ed2d8f71bb36856be36ed853b21481ed0005b30c5'
Assert-LfPin $replay 'c014960d2dc1a67aba8613729daf6a5d37ef3bdca041fbb543cecf813ec0fc15'
Assert-LfPin $pack 'b86c7fd9145f12139a487be8ae7a0f080be8085e413278db9f1570107234be66'
Assert-LfPin (Join-Path $replayHome 'candidate_pack_r12.py') 'd28079583baec23f4f6119dd414953f1c6fc57c9e393b1820457925acc6ffa96'
$py=(Get-Command python.exe -CommandType Application -ErrorAction Stop|Select-Object -First 1).Source
$keys=@('TEMP','TMP','TMPDIR','POWERSHELL_TELEMETRY_OPTOUT')
$prior=@{}
foreach($k in $keys) { $prior[$k] = [Environment]::GetEnvironmentVariable($k,'Process') }
$inside=Join-Path $temp ('r17-'+[Guid]::NewGuid().ToString('N').Substring(0,12))
[IO.Directory]::CreateDirectory($inside)|Out-Null
Push-Location -LiteralPath $root
try {
    foreach($k in @('TEMP','TMP','TMPDIR')) { [Environment]::SetEnvironmentVariable($k,$inside,'Process') }
    [Environment]::SetEnvironmentVariable('POWERSHELL_TELEMETRY_OPTOUT','1','Process')
    & $py -B -I -S $pack --check
    if ($LASTEXITCODE -ne 0) { throw 'SOURCE_PACKAGE_NOT_VERIFIED' }
    & $py -B -I -S $replay
    if ($LASTEXITCODE -ne 0) { throw 'FIXTURE_HELD_NO_AUTOMATIC_RERUN' }
} finally {
    Pop-Location
    foreach($k in $keys) { [Environment]::SetEnvironmentVariable($k,$prior[$k],'Process') }
}
