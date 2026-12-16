#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('WorkspaceCheck','PythonUnit')][string]$Check = 'WorkspaceCheck',
    [ValidatePattern('^[0-9a-fA-F]{64}$')][string]$PythonSha256,
    [switch]$OwnerWorkspaceCheck,
    [Security.SecureString]$BootstrapPassword
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT' -or $PSVersionTable.PSEdition -ne 'Desktop' -or
    -not [Environment]::Is64BitProcess -or
    $ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
    throw 'Requires 64-bit Windows PowerShell 5.1 under existing host policy.'
}
$caller = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
$isAdmin=$caller.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (($isAdmin -and (-not $OwnerWorkspaceCheck -or $Check -ne 'WorkspaceCheck')) -or
    ($OwnerWorkspaceCheck -and (-not $isAdmin -or $Check -ne 'WorkspaceCheck')) -or
    ($null -ne $BootstrapPassword -and -not $OwnerWorkspaceCheck) -or
    $Host.Name -ne 'ConsoleHost' -or -not [Environment]::UserInteractive -or
    [Console]::IsInputRedirected -or [Console]::IsOutputRedirected -or
    $null -ne (Get-Variable -Name PSSenderInfo -ValueOnly -ErrorAction SilentlyContinue)) {
    throw 'Use a local interactive console. The owner-only route can run WorkspaceCheck; PythonUnit requires a non-elevated launch.'
}
$dev = Get-LocalUser -Name 'DFDevRunner' -ErrorAction Stop
if (-not $dev.Enabled) { throw 'DFDevRunner is disabled; nothing was started.' }
if ($Check -eq 'PythonUnit' -and -not $PythonSha256) { throw 'An approved Python SHA-256 is required.' }
$programFiles = [Environment]::GetFolderPath('ProgramFiles')
$system = [Environment]::GetFolderPath('System')
if (-not $programFiles -or -not $system) { throw 'Windows locations unavailable.' }
$worker = Join-Path $programFiles 'DistillFlow-Dev\Runtime\Invoke-DistillFlowDevChecks.ps1'
$exe = Join-Path $system 'WindowsPowerShell\v1.0\powershell.exe'
if ($worker -match '[\x00-\x1f"]' -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'Fixed launch paths unavailable.' }

function Test-DevReceipt {
    param($Row,[string]$Nonce,[string]$Kind)
    return ($null -ne $Row -and $Row.runId -ceq $Nonce -and $Row.check -ceq $Kind -and
       $Row.status -ceq 'DEV_CHECK_PASS' -and $Row.actualStandardToken -is [bool] -and
       $Row.actualStandardToken -and $Row.formalAcceptance -is [bool] -and -not $Row.formalAcceptance)
}
$runId = [Guid]::NewGuid().ToString('N')
$logRoot = Join-Path ([IO.Path]::GetTempPath()) ('df-dev-check-' + $runId)
if (Test-Path -LiteralPath $logRoot) { throw 'Run log path already exists.' }
New-Item -Path $logRoot -ItemType Directory -ErrorAction Stop | Out-Null
$stdout = Join-Path $logRoot 'stdout.txt'
$stderr = Join-Path $logRoot 'stderr.txt'
$workerArgs = @('-NoLogo','-NoProfile','-NonInteractive','-File',('"' + $worker + '"'),
                '-Check',$Check,'-RunId',$runId)
if ($Check -eq 'PythonUnit') { $workerArgs += @('-PythonSha256',$PythonSha256) }
$password = if ($null -ne $BootstrapPassword) { $BootstrapPassword.Copy() }
    else { Read-Host 'Enter only the local DFDevRunner password' -AsSecureString }
try {
    if ($password.Length -eq 0) { throw 'Empty password; no run started.' }
    $cred = [Management.Automation.PSCredential]::new(($env:COMPUTERNAME + '\DFDevRunner'),$password)
    $proc = Start-Process -FilePath $exe -ArgumentList $workerArgs -WorkingDirectory $system `
        -Credential $cred -LoadUserProfile -UseNewEnvironment -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $stdout -RedirectStandardError $stderr -ErrorAction Stop
} finally {
    if ($null -ne $password) { $password.Dispose() }
    Remove-Variable -Name cred,password -ErrorAction SilentlyContinue
}
$patience = if ($Check -eq 'PythonUnit') { 300000 } else { 60000 }
if (-not $proc.WaitForExit($patience)) { throw "HOLD: child still running; do not retry. Local logs: $logRoot" }
$exitKnown = $null -ne $proc.ExitCode
if ($exitKnown -and $proc.ExitCode -ne 0) { throw "HOLD: child failed. Local logs: $logRoot" }
if (-not (Test-Path -LiteralPath $stdout -PathType Leaf) -or (Get-Item -LiteralPath $stdout).Length -gt 1048576) {
    throw "HOLD: no bounded child output. Local logs: $logRoot"
}
$proofs = @(Get-Content -LiteralPath $stdout | Where-Object { $_.StartsWith('DF_DEV_RECEIPT ') })
if ($proofs.Count -ne 1) { throw "HOLD: missing or ambiguous child receipt. Local logs: $logRoot" }
$row = $proofs[0].Substring('DF_DEV_RECEIPT '.Length) | ConvertFrom-Json
if (-not (Test-DevReceipt $row $runId $Check)) { throw "HOLD: child receipt mismatched. Local logs: $logRoot" }
[ordered]@{status='DEV_CHECK_PASS';check=$Check;exitCodeVerified=$exitKnown;childReceiptVerified=$true;localLogs=$logRoot;formalAcceptance=$false} | ConvertTo-Json -Compress
