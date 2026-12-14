# W07 synthetic test provisioning. No code below executes a test.
[CmdletBinding(SupportsShouldProcess=$true)]
param(
 [switch]$ApplyProvision,
 [string]$Scope,
 [string]$KitZip
)
$ErrorActionPreference='Stop'
$runner='W07Runner'
$token=New-Object Security.Principal.WindowsPrincipal ([Security.Principal.WindowsIdentity]::GetCurrent())
$isAdmin=$token.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
try{$u=Get-LocalUser -Name $runner -ErrorAction Stop}
catch{
 if($_.FullyQualifiedErrorId -like 'UserNotFound,*'){$u=$null}else{throw}
}
if(!$ApplyProvision){
 [ordered]@{mode='PLAN_ONLY';account_exists=($null -ne $u);account_enabled=($null -ne $u -and $u.Enabled);
 may_create_only_if_absent=$true;requested_changes='One non-administrator local test user if absent; Users membership only for new account; exact new isolated ProgramData root and ACLs only';
 real_collection=$false;test_run=$false}|ConvertTo-Json
 return
}
if(!$isAdmin -or $Scope -ne 'W07-ORDINARY-SYNTHETIC-PROVISION-ONLY'){throw 'STOP: apply requires separately approved provisioning and an administrator preparation shell.'}
$kit=(Resolve-Path -LiteralPath $KitZip).ProviderPath
$kitPin='45535eb05977074e096c463b35147d142b259eee818a07e224de888f5c5ea337'
if((Get-FileHash -Algorithm SHA256 -LiteralPath $kit).Hash -ne $kitPin){throw 'STOP: wrong BR004 test package.'}
$guard=Join-Path $PSScriptRoot 'runner_token_gate.py'
if((Get-FileHash -Algorithm SHA256 -LiteralPath $guard).Hash -ne 'c1a82dc951c8f2dc573c317e36eceb02fa46d42864ec570fc1bdd20d5752b93e'){throw 'STOP: guard digest mismatch.'}
$adminSID=[Security.Principal.SecurityIdentifier]'S-1-5-32-544'
$systemSID=[Security.Principal.SecurityIdentifier]'S-1-5-18'
$base=(Resolve-Path -LiteralPath ([Environment]::GetFolderPath('CommonApplicationData'))).ProviderPath
if((Get-Item -Force -LiteralPath $base).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'STOP: preparation root is redirected.'}
$root=Join-Path $base ('DistillFlow-W07-Synthetic-'+[Guid]::NewGuid().ToString('N'))
if(Test-Path -LiteralPath $root){throw 'STOP: root collision.'}
if(!$PSCmdlet.ShouldProcess($root,'Provision W07 synthetic-only test directory and, only if missing, W07Runner')){return}
$created=$false
function Set-OnlyTestDirectoryAcl([string]$path,[Security.Principal.SecurityIdentifier]$runnerSID,[string]$runnerRights){
 $a=New-Object Security.AccessControl.DirectorySecurity
 $a.SetAccessRuleProtection($true,$false)
 $a.SetOwner($adminSID)
 $inherit=[Security.AccessControl.InheritanceFlags]'ContainerInherit,ObjectInherit'
 foreach($who in @($adminSID,$systemSID,$runnerSID)){
  $rights=if($who -eq $runnerSID){$runnerRights}else{'FullControl'}
  $r=New-Object Security.AccessControl.FileSystemAccessRule($who,([Security.AccessControl.FileSystemRights]$rights),$inherit,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AccessControlType]::Allow)
  [void]$a.AddAccessRule($r)
 }
 Set-Acl -LiteralPath $path -AclObject $a
}
try{
 if($null -eq $u){
  $net = Join-Path $env:SystemRoot 'System32\net.exe'
  if ((Get-AuthenticodeSignature -LiteralPath $net).Status -ne 'Valid') { throw 'STOP: native account tool signature invalid.' }
  Write-Host 'Preparing W07Runner only. Enter the new password twice here; do not send it in chat.'
  & $net user $runner '*' /add
  if ($LASTEXITCODE -ne 0) { throw 'STOP: native account creation did not confirm success. No automatic retry.' }
  $created = $true
  $u = Get-LocalUser -Name $runner -ErrorAction Stop

  $users=@(Get-LocalGroupMember -SID 'S-1-5-32-545' -ErrorAction Stop)
  if(!($users | Where-Object {$_.SID.Value -eq $u.SID.Value})){
   Add-LocalGroupMember -SID 'S-1-5-32-545' -Member $u -ErrorAction Stop
  }
 }
 if(!$u.Enabled){throw 'STOP: existing runner disabled; do not enable without separate scope.'}
 $adminMembers=@(Get-LocalGroupMember -SID 'S-1-5-32-544' -ErrorAction Stop)
 if($adminMembers | Where-Object {$_.SID.Value -eq $u.SID.Value}){throw 'STOP: runner is directly in Administrators.'}
 New-Item -ItemType Directory -Path $root | Out-Null
 Set-OnlyTestDirectoryAcl $root $u.SID 'ReadAndExecute'
 $input=Join-Path $root 'input'
 $scratch=Join-Path $root 'scratch'
 New-Item -ItemType Directory -Path $input,$scratch | Out-Null
 Set-OnlyTestDirectoryAcl $input $u.SID 'ReadAndExecute'
 Set-OnlyTestDirectoryAcl $scratch $u.SID 'Modify'
 Expand-Archive -LiteralPath $kit -DestinationPath $input
 Copy-Item -LiteralPath $guard -Destination (Join-Path $input 'runner_token_gate.py')
 $manifest=[ordered]@{schema='W07_SYNTHETIC_PREP_V1';runner_name=$runner;runner_sid=$u.SID.Value;
   account_created_by_this_run=$created;root=$root;kit_sha256=$kitPin;input=$input;scratch=$scratch;
   runner_gate_sha256='c1a82dc951c8f2dc573c317e36eceb02fa46d42864ec570fc1bdd20d5752b93e';provisioned_only=$true;tested=$false;not_independent_control_domain=$true}
 $manifest | ConvertTo-Json | Set-Content -Encoding UTF8 -LiteralPath (Join-Path $input 'prep.json')
 Write-Output ('PROVISIONED_NOT_RUN '+(Join-Path $input 'prep.json'))
}
catch{
 Write-Warning ('PARTIAL_SETUP_HOLD: no test started; preserve for exact rollback. Root='+$root+
   '; account_created_by_this_run='+$created+'; account_sid='+$(if($u){$u.SID.Value}else{'unknown'}))
 throw
}
