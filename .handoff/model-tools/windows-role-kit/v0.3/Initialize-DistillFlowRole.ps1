#Requires -Version 5.1
[CmdletBinding(SupportsShouldProcess, ConfirmImpact='High')]
param(
  [ValidateSet('Plan','Inspect','Install')][string]$Mode='Plan',
  [ValidateSet('Dev','Q01','Q04')][string]$Lane='Dev',
  [switch]$VerifyDevAfterInstall
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT' -or $PSVersionTable.PSEdition -ne 'Desktop' -or
    -not [Environment]::Is64BitProcess -or
    $ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
    throw 'Requires 64-bit Windows PowerShell 5.1 FullLanguage under existing host policy.'
}
Import-Module Microsoft.PowerShell.LocalAccounts -ErrorAction Stop
$Admins='S-1-5-32-544'; $System='S-1-5-18'; $Users='S-1-5-32-545'
$UsersSid=[Security.Principal.SecurityIdentifier]::new($Users)
$principal=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if ($Mode -eq 'Install' -and -not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Install needs an already elevated administrator. No elevation is attempted.'
}
if ($VerifyDevAfterInstall -and ($Lane -ne 'Dev' -or $Mode -ne 'Install')) {
    throw 'Automatic first self-check is only for a fresh Dev install.'
}
$plans=@{
  Dev=@{Folder='DistillFlow-Dev'; Roles=@('DFDevRunner'); Leaves=@{Runtime=@{DFDevRunner='ReadAndExecute'}; Workspace=@{DFDevRunner='Modify'}}}
  Q01=@{Folder='DistillFlow-Q01'; Roles=@('DFQ01Authority','DFQ01Observer'); Leaves=@{Runtime=@{DFQ01Authority='ReadAndExecute';DFQ01Observer='ReadAndExecute'}; Authority=@{DFQ01Authority='Modify'}; Custody=@{DFQ01Observer='Modify'}}}
  Q04=@{Folder='DistillFlow-R55'; Roles=@('DFR55Observer'); Leaves=@{Runtime=@{DFR55Observer='ReadAndExecute'}; Authority=@{DFR55Observer='Modify'}; Custody=@{DFR55Observer='Modify'}}}
}
$p=$plans[$Lane]
$pf=[Environment]::GetFolderPath([System.Environment+SpecialFolder]::ProgramFiles)
if (-not $pf -or -not [IO.Path]::IsPathRooted($pf)) { throw 'Program Files path unverified.' }
$root=Join-Path $pf $p.Folder
$receiptPath=Join-Path $root 'layout-v1.json'
$workerPin='b948c8f676d122cb623d8acbcaec44fa33926774b2cb90c5ccff8ab741953614'
$workerName='Invoke-DistillFlowDevChecks.ps1'
$workerBytes=$null
$launcherName='Start-DistillFlowDevChecks.ps1'
$launcherPin='12f12f1f72bc9027e48279e181882f16df01e29eb59dc9c7e7cd656a36706c39'
$launcherBytes=$null
$devCheckSecret=$null
function Get-ExactItem([string]$Path) {
  try { Get-Item -LiteralPath $Path -Force -ErrorAction Stop }
  catch [System.Management.Automation.ItemNotFoundException] { $null }
}
function Assert-Node([string]$Path,[bool]$Directory) {
  $node=Get-ExactItem $Path
  if ($null -eq $node -or $node.PSIsContainer -ne $Directory -or
      ($node.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Missing, wrong type, or reparse point: $Path" }
}
$ancestors=@(); $cursor=[IO.DirectoryInfo]::new($pf)
while ($null -ne $cursor) { $ancestors=@($cursor.FullName)+$ancestors; $cursor=$cursor.Parent }
foreach ($ancestor in $ancestors) { Assert-Node $ancestor $true }
function Get-Role([string]$Name) { Get-LocalUser | Where-Object { $_.Name -ieq $Name } }
$plan=[ordered]@{
  status='PLAN_ONLY';lane=$Lane;root=$root;roles=@($p.Roles);leaves=$p.Leaves
  localGroup='Users only';existingObjects='Never changed';runtimeDispatch=$false;stagesPinnedDevWorker=($Lane -eq 'Dev')
}
if ($Mode -eq 'Plan') { $plan | ConvertTo-Json -Depth 6; return }
function Test-OwnerApproval {
  param([string]$Answer,[string]$Name)
  return ($Answer -ceq ('INSTALL ' + $Name.ToUpperInvariant()))
}
function Assert-Standard([string]$Name,[bool]$Enabled) {
  $account=Get-Role $Name
  if ($null -eq $account -or $account.Enabled -ne $Enabled) { throw "Role missing or enablement mismatch: $Name" }
  $groups=@(Get-LocalGroup | ForEach-Object {
    $g=$_
    $members=@(Get-LocalGroupMember -SID $g.SID -ErrorAction Stop)
    if ($members | Where-Object { $_.SID.Value -eq $account.SID.Value }) { $g.SID.Value }
  })
  if ($groups.Count -ne 1 -or $groups[0] -cne $Users) { throw "Unexpected direct local group membership: $Name" }
}
function Set-Rule($Acl,[string]$Sid,$Rights,$Inheritance,$Propagation) {
  $rule=[Security.AccessControl.FileSystemAccessRule]::new(
      [Security.Principal.SecurityIdentifier]::new($Sid),[Security.AccessControl.FileSystemRights]$Rights,
      [Security.AccessControl.InheritanceFlags]$Inheritance,[Security.AccessControl.PropagationFlags]$Propagation,
      [Security.AccessControl.AccessControlType]::Allow)
  $Acl.AddAccessRule($rule)
}
function New-Dacl([hashtable]$RoleRights,[hashtable]$Sids) {
  $acl=[Security.AccessControl.DirectorySecurity]::new()
  $acl.SetAccessRuleProtection($true,$false)
  $acl.SetOwner([Security.Principal.SecurityIdentifier]::new($Admins))
  $inherit='ContainerInherit,ObjectInherit'
  Set-Rule $acl $Admins 'FullControl' $inherit 'None'
  Set-Rule $acl $System 'FullControl' $inherit 'None'
  foreach ($name in $RoleRights.Keys) {
    if ($RoleRights[$name] -eq 'Modify') {
      # Role may maintain contents, but cannot remove the role root itself.
      Set-Rule $acl $Sids[$name] 'ReadAndExecute,Write' 'None' 'None'
      Set-Rule $acl $Sids[$name] 'Modify' $inherit 'InheritOnly'
    } else {
      Set-Rule $acl $Sids[$name] $RoleRights[$name] $inherit 'None'
    }
  }
  $acl
}
function Get-Rules($Acl) {
  $Acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]) | ForEach-Object {
    '{0}|{1}|{2}|{3}|{4}|{5}' -f $_.IdentityReference.Value,[int]$_.FileSystemRights,[int]$_.InheritanceFlags,[int]$_.PropagationFlags,[int]$_.AccessControlType,$_.IsInherited
  } | Sort-Object
}
function Assert-LayoutAcl([string]$Path,$Expected) {
  Assert-Node $Path $true
  $acl=Get-Acl -LiteralPath $Path
  if (-not $acl.AreAccessRulesProtected -or -not $acl.AreAccessRulesCanonical -or
      $acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -cne $Admins -or
      (@(Get-Rules $Expected) -join ';') -cne (@(Get-Rules $acl) -join ';')) { throw "ACL/owner mismatch: $Path" }
}
try {
$rootRights=@{}; foreach ($role in $p.Roles) { $rootRights[$role]='ReadAndExecute' }
if ($Mode -eq 'Install') {
  if ($null -ne (Get-ExactItem $root)) { throw 'Project root already exists; no overwrite, repair or adoption.' }
  foreach ($role in $p.Roles) { if ($null -ne (Get-Role $role)) { throw "Role already exists; no overwrite or adoption: $role" } }
  if ($VerifyDevAfterInstall) { Write-Host ($plan | ConvertTo-Json -Depth 6) }
  else { $plan | ConvertTo-Json -Depth 6 }
  if ($WhatIfPreference) {
    [void]$PSCmdlet.ShouldProcess($root,'Create fresh lane-local standard identities and protected directories')
    return
  }
  if ($Host.Name -ne 'ConsoleHost' -or -not [Environment]::UserInteractive -or
      [Console]::IsInputRedirected -or [Console]::IsOutputRedirected -or
      $null -ne (Get-Variable -Name PSSenderInfo -ValueOnly -ErrorAction SilentlyContinue)) {
    throw 'Install requires the local interactive administrator console, not redirected input or remoting.'
  }
  $phrase='INSTALL ' + $Lane.ToUpperInvariant()
  $answer=Read-Host "Type $phrase to accept the displayed changes; anything else cancels"
  if (-not (Test-OwnerApproval $answer $Lane)) { 'CANCELLED_NO_CHANGES'; return }
  # The exact local phrase above is the required confirmation; no duplicate prompt.
  # A caller's -Confirm:$false cannot bypass the phrase.
  $ConfirmPreference='None'
  if (-not $PSCmdlet.ShouldProcess($root,'Create fresh lane-local standard identities and protected directories')) { return }
  if ($null -ne (Get-ExactItem $root)) { throw 'Root appeared during approval; stop without changing it.' }
  foreach ($role in $p.Roles) { if ($null -ne (Get-Role $role)) { throw "Role appeared during approval: $role" } }
  if ($Lane -eq 'Dev') {
    $workerSource=Join-Path $PSScriptRoot $workerName
    Assert-Node $workerSource $false
    if ((Get-Item -LiteralPath $workerSource).Length -gt 131072) { throw 'Dev worker exceeds size cap.' }
    $workerBytes=[IO.File]::ReadAllBytes($workerSource)
    $hasher=[Security.Cryptography.SHA256]::Create()
    try { $actual=([BitConverter]::ToString($hasher.ComputeHash($workerBytes))).Replace('-','').ToLowerInvariant() }
    finally { $hasher.Dispose() }
    if ($workerBytes.Length -gt 131072 -or $actual -cne $workerPin) { throw 'Bundled Dev worker digest mismatched. No account created.' }
    $launcherSource=Join-Path $PSScriptRoot $launcherName
    Assert-Node $launcherSource $false
    if ((Get-Item -LiteralPath $launcherSource).Length -gt 131072) { throw 'Dev launcher exceeds size cap.' }
    $launcherBytes=[IO.File]::ReadAllBytes($launcherSource)
    $hasher=[Security.Cryptography.SHA256]::Create()
    try { $actual=([BitConverter]::ToString($hasher.ComputeHash($launcherBytes))).Replace('-','').ToLowerInvariant() }
    finally { $hasher.Dispose() }
    if ($launcherBytes.Length -gt 131072 -or $actual -cne $launcherPin) { throw 'Bundled Dev launcher digest mismatched. No account created.' }
  }
  $passwords=@{}
  try {
    foreach ($role in $p.Roles) { $passwords[$role]=Read-Host "Set a unique password for $role locally" -AsSecureString }
    if ($VerifyDevAfterInstall) { $devCheckSecret=$passwords['DFDevRunner'].Copy() }
    foreach ($role in $p.Roles) {
      $new=New-LocalUser -Name $role -Password $passwords[$role] -Disabled -Description "DistillFlow isolated $Lane role"
      $already=Get-LocalGroupMember -SID $UsersSid | Where-Object { $_.SID.Value -eq $new.SID.Value }
      if (-not $already) { Add-LocalGroupMember -SID $UsersSid -Member $new }
      Assert-Standard $role $false
    }
  } finally { foreach ($secret in $passwords.Values) { $secret.Dispose() }; $passwords.Clear() }
}
$sids=@{}; foreach ($role in $p.Roles) {
  $account=Get-Role $role
  if ($null -eq $account) { throw "Role absent: $role" }
  $sids[$role]=$account.SID.Value
}
$rootAcl=New-Dacl $rootRights $sids
if ($Mode -eq 'Install') {
  if ($null -ne (Get-ExactItem $root)) { throw 'Root appeared during preparation; stop without changing it.' }
  [void][IO.Directory]::CreateDirectory($root,$rootAcl)
}
Assert-LayoutAcl $root $rootAcl
foreach ($leaf in ($p.Leaves.Keys | Sort-Object)) {
  $d=Join-Path $root $leaf; $expected=New-Dacl $p.Leaves[$leaf] $sids
  if ($Mode -eq 'Install') {
    if ($null -ne (Get-ExactItem $d)) { throw "Leaf already exists: $leaf" }
    [void][IO.Directory]::CreateDirectory($d,$expected)
  }
  Assert-LayoutAcl $d $expected
}
if ($Lane -eq 'Dev') {
  $protectedWorker=Join-Path (Join-Path $root 'Runtime') $workerName
  if ($Mode -eq 'Install') {
    $workerFile=[IO.File]::Open($protectedWorker,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $workerFile.Write($workerBytes,0,$workerBytes.Length); $workerFile.Flush($true) }
    finally { $workerFile.Dispose() }
  }
  $protectedLauncher=Join-Path (Join-Path $root 'Runtime') $launcherName
  if ($Mode -eq 'Install') {
    $launcherFile=[IO.File]::Open($protectedLauncher,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $launcherFile.Write($launcherBytes,0,$launcherBytes.Length); $launcherFile.Flush($true) }
    finally { $launcherFile.Dispose() }
  }
  Assert-Node $protectedWorker $false
  if ((Get-Item -LiteralPath $protectedWorker).Length -gt 131072 -or
      (Get-FileHash -LiteralPath $protectedWorker -Algorithm SHA256).Hash -ine $workerPin) {
    throw 'Protected Dev worker missing or not pinned. Do not launch.'
  }
  Assert-Node $protectedLauncher $false
  if ((Get-Item -LiteralPath $protectedLauncher).Length -gt 131072 -or
      (Get-FileHash -LiteralPath $protectedLauncher -Algorithm SHA256).Hash -ine $launcherPin) {
    throw 'Protected Dev launcher missing or not pinned. Do not launch.'
  }
}
$expectedReceipt=[ordered]@{schema='DF-WIN-ROLE-LAYOUT/1';lane=$Lane;roles=@($p.Roles | ForEach-Object { [ordered]@{name=$_;sid=$sids[$_]} })}
$body=$expectedReceipt | ConvertTo-Json -Depth 5 -Compress
if ($Mode -eq 'Install') {
  foreach ($role in $p.Roles) { Assert-Standard $role $false }
  foreach ($role in $p.Roles) { Enable-LocalUser -Name $role }
  foreach ($role in $p.Roles) { Assert-Standard $role $true }
  $enc=[Text.UTF8Encoding]::new($false); $bytes=$enc.GetBytes($body)
  $f=[IO.File]::Open($receiptPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
  try { $f.Write($bytes,0,$bytes.Length); $f.Flush($true) } finally { $f.Dispose() }
}
Assert-Node $receiptPath $false
if ((Get-Item -LiteralPath $receiptPath).Length -gt 8192 -or [IO.File]::ReadAllText($receiptPath) -cne $body) {
  throw 'Layout receipt mismatch.'
}
foreach ($role in $p.Roles) { Assert-Standard $role $true }
[ordered]@{status='STATIC_LAYOUT_VERIFIED_NO_DISPATCH';lane=$Lane;root=$root;roles=@($p.Roles);effectiveRightProof=$false;runtimeAdmission=$false;dispatched=$false} | ConvertTo-Json -Compress

if ($VerifyDevAfterInstall) {
  if ($null -eq $devCheckSecret) { throw 'Dev account installed but self-check credential unavailable. Do not reinstall.' }
  try { & $protectedLauncher -OwnerWorkspaceCheck -BootstrapPassword $devCheckSecret }
  catch { Write-Error ('DEV_INSTALLED_CHECK_PENDING: ' + $_.Exception.Message + ' Do not reinstall. Use Check only.') }
}
} finally {
  if ($null -ne $devCheckSecret) { $devCheckSecret.Dispose() }
}
