#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('WorkspaceCheck','PythonUnit')][string]$Check = 'WorkspaceCheck',
    [ValidatePattern('^[0-9a-fA-F]{64}$')][string]$PythonSha256,
    [ValidatePattern('^[0-9a-f]{32}$')][string]$RunId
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
$threadId = [Security.Principal.WindowsIdentity]::GetCurrent($true)
if ($null -ne $threadId) { $threadId.Dispose(); throw 'Thread impersonation is not allowed.' }
if (-not $runAs.Enabled -or $current.User.Value -cne $runAs.SID.Value -or
    @($current.Groups | Where-Object { $_.Value -eq 'S-1-5-32-544' }).Count -gt 0) {
    throw 'Run this from an existing non-administrator DFDevRunner session.'
}

$nativeWho = Join-Path ([Environment]::GetFolderPath('System')) 'whoami.exe'
$groupRows = & $nativeWho /groups /fo csv /nh
if ($LASTEXITCODE -ne 0) { throw 'Unable to verify child integrity.' }
$groups = @($groupRows | Where-Object { $_ } | ConvertFrom-Csv -Header Label,Kind,Sid,State)
$labels = @($groups | Where-Object { $_.Sid -match '^S-1-16-[0-9]+$' })
if ($labels.Count -ne 1 -or $labels[0].Sid -ne 'S-1-16-8192') { throw 'Expected medium integrity.' }
$privRows = & $nativeWho /priv /fo csv /nh
if ($LASTEXITCODE -ne 0) { throw 'Unable to verify child privileges.' }
$priv = @($privRows | Where-Object { $_ } | ConvertFrom-Csv -Header Privilege,Label,State)
$forbidden = @('SeTcbPrivilege','SeDebugPrivilege','SeAssignPrimaryTokenPrivilege','SeImpersonatePrivilege',
               'SeBackupPrivilege','SeRestorePrivilege','SeTakeOwnershipPrivilege','SeLoadDriverPrivilege','SeSecurityPrivilege')
if ($priv.Count -eq 0 -or @($priv | Where-Object { $_.Privilege -notmatch '^Se[A-Za-z]+Privilege$' -or $_.Privilege -in $forbidden }).Count -ne 0) {
    throw 'Child privilege set could not be verified as standard.'
}
function Write-DevReceipt {
    $report = [ordered]@{status='DEV_CHECK_PASS';check=$Check;runId=$RunId;actualStandardToken=$true;formalAcceptance=$false} | ConvertTo-Json -Compress
    if ($RunId) { 'DF_DEV_RECEIPT ' + $report } else { $report }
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
RequirePlainItem $PSCommandPath $false
if ((Get-Item -LiteralPath $PSCommandPath -Force).FullName -ine (Join-Path $runtime 'Invoke-DistillFlowDevChecks.ps1')) {
    throw 'Run only the staged worker in the fixed protected Dev Runtime.'
}
if ($Check -eq 'WorkspaceCheck') {
    $probe = Join-Path $workspace ('.df-check-' + [guid]::NewGuid().ToString('N'))
    $stream = [IO.File]::Open($probe,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $stream.WriteByte(42); $stream.Flush($true) } finally { $stream.Dispose() }
    Remove-Item -LiteralPath $probe -ErrorAction Stop
    Write-DevReceipt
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
Write-DevReceipt
