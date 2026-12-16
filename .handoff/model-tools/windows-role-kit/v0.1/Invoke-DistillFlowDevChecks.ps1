#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('WorkspaceCheck','PythonUnit')][string]$Check = 'WorkspaceCheck',
    [ValidatePattern('^[0-9a-fA-F]{64}$')][string]$PythonSha256
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT' -or $PSVersionTable.PSEdition -ne 'Desktop' -or
    -not [Environment]::Is64BitProcess -or
    $ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
    throw 'Requires 64-bit Windows PowerShell 5.1 under existing host policy.'
}
$runAs = Get-LocalUser -Name 'DFDevRunner' -ErrorAction Stop
$current = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $runAs.Enabled -or $current.User.Value -cne $runAs.SID.Value -or
    @($current.Groups | Where-Object { $_.Value -eq 'S-1-5-32-544' }).Count -gt 0) {
    throw 'Run this from an existing non-administrator DFDevRunner session.'
}

function RequirePlainItem([string]$Path, [bool]$IsDirectory) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    if ([bool]$item.PSIsContainer -ne $IsDirectory -or
        ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Unexpected filesystem object: $Path"
    }
}
$programFiles = [Environment]::GetFolderPath('ProgramFiles')
$root = Join-Path $programFiles 'DistillFlow-Dev'
$runtime = Join-Path $root 'Runtime'
$workspace = Join-Path $root 'Workspace'
if (-not $programFiles) { throw 'Program Files directory unavailable.' }
for ($parent = [IO.DirectoryInfo]::new($workspace); $null -ne $parent; $parent = $parent.Parent) {
    RequirePlainItem $parent.FullName $true
}
RequirePlainItem $runtime $true
if ($Check -eq 'WorkspaceCheck') {
    $probe = Join-Path $workspace ('.df-check-' + [guid]::NewGuid().ToString('N'))
    $stream = [IO.File]::Open($probe,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $stream.WriteByte(42); $stream.Flush($true) } finally { $stream.Dispose() }
    Remove-Item -LiteralPath $probe -ErrorAction Stop
    [pscustomobject]@{ check='WorkspaceCheck'; status='DEVELOPMENT_WORKSPACE_WRITE_OK'; formalAcceptance=$false } | ConvertTo-Json -Compress
    return
}
if (-not $PythonSha256) { throw 'Supply the independently approved Python binary SHA-256.' }
$python = Join-Path $runtime 'python.exe'
$tests = Join-Path $workspace 'tests'
RequirePlainItem $python $false
RequirePlainItem $tests $true
if ((Get-FileHash -LiteralPath $python -Algorithm SHA256).Hash -ine $PythonSha256) {
    throw 'Protected Python binary does not match the approved digest.'
}
# Tests execute repository code with this standard account's rights; this is not a malware sandbox.
Push-Location -LiteralPath $workspace
try {
    & $python -E -s -m unittest discover -s tests -p 'test_*.py'
    $code = $LASTEXITCODE
} finally { Pop-Location }
if ($code -ne 0) { throw "PythonUnit failed (exit $code)." }
