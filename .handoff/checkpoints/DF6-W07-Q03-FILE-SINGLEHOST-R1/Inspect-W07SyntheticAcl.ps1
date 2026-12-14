
param(
 [Parameter(Mandatory=$true)][string]$SyntheticRoot,
 [Parameter(Mandatory=$true)][string]$SyntheticAccount
)
$ErrorActionPreference='Stop'
$base=(Get-Item -LiteralPath $env:ProgramData -Force).FullName
if($SyntheticRoot -notmatch '^[A-Za-z]:\\ProgramData\\DistillFlow-W07-Synthetic-[0-9a-fA-F]{32}$'){
 throw 'SYNTHETIC_FIXTURE_PATH_REQUIRED'
}
$rootItem=Get-Item -LiteralPath $SyntheticRoot -Force
if((Split-Path -Parent $rootItem.FullName) -ne $base){throw 'UNEXPECTED_PARENT'}
$me=Get-LocalUser -Name $SyntheticAccount
$sidType=[Security.Principal.SecurityIdentifier]
$admin='S-1-5-32-544'
$system='S-1-5-18'
$allow=[Security.AccessControl.AccessControlType]::Allow
$full=[int64][Security.AccessControl.FileSystemRights]::FullControl
$writeMask=2 -bor 4 -bor 16 -bor 64 -bor 256
function AllowedFor($rules,[string]$id){
 [int64]$mask=0
 foreach($rule in @($rules)){
  if($rule.IdentityReference.Value -eq $id -and $rule.AccessControlType -eq $allow){
   $mask=$mask -bor [int64]$rule.FileSystemRights
  }
 }
 return $mask
}
$paths=[ordered]@{ root=$rootItem.FullName; input=(Join-Path $rootItem.FullName 'input'); scratch=(Join-Path $rootItem.FullName 'scratch') }
$checked=[ordered]@{}
foreach($folder in @($base)+@($paths.Values)){
 $I=Get-Item -LiteralPath $folder -Force -ErrorAction Stop
 if(!$I.PSIsContainer -or ($I.Attributes -band [IO.FileAttributes]::ReparsePoint)){
  throw 'UNSAFE_FIXTURE_ANCESTRY'
 }
}
foreach($name in $paths.Keys){
 $acl=Get-Acl -LiteralPath $paths[$name]
 $rules=@($acl.GetAccessRules($true,$true,$sidType))
 $m=AllowedFor $rules $me.SID.Value
 $checked[$name]=[ordered]@{
   admin_owner=($acl.GetOwner($sidType).Value -eq $admin)
   dacl_inheritance_protected=$acl.AreAccessRulesProtected
   administrators_have_explicit_full_control=((AllowedFor @($rules|Where-Object {-not $_.IsInherited}) $admin) -band $full) -eq $full
   system_have_explicit_full_control=((AllowedFor @($rules|Where-Object {-not $_.IsInherited}) $system) -band $full) -eq $full
   named_runner_has_direct_write_ace=(($m -band $writeMask) -ne 0)
   named_runner_has_direct_acl_or_owner_write_ace=(($m -band (0x40000 -bor 0x80000)) -ne 0)
   unexpected_principal_ace_count=@($rules|Where-Object {$_.IdentityReference.Value -notin @($admin,$system,$me.SID.Value)}).Count
 }
}
[ordered]@{
 scope='prior_synthetic_runner_direct_ace_metadata_only'
 folders=$checked
 named_runner_enabled=$me.Enabled
 actual_etl_controller_verified=$false
 actual_etl_writer_verified=$false
 held_custody_root_verified=$false
 effective_access_test_run=$false
 live_endpoints_bound=0
 capture_started=$false
 files_or_permissions_changed=$false
 admission='HOLD_NOT_ARMED'
}|ConvertTo-Json -Depth 5 -Compress
