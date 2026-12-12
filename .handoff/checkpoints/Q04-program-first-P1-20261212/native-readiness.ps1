# Q04 NativeRunPreflight P1, read-only, fixed inputs, no execution or policy changes. Exit 79 is HOLD.
$ErrorActionPreference='Stop'
$results=[Collections.Generic.List[object]]::new()
function Check([string]$id,[scriptblock]$body){
 try{$pass=& $body; $results.Add([pscustomobject]@{id=$id;ok=($pass -is [bool] -and $pass);failure=$null})}
 catch{$results.Add([pscustomobject]@{id=$id;ok=$false;failure=$_.FullyQualifiedErrorId})}
}
$root='C:\ProgramData\DistillFlow-W07-Q04-Lab-R1'
$f="$root\Link-Life-F1-02\fixed_life.exe"
$c="$root\Build-Witness-C1a-01\witness_c1a.exe"
$svc='DFW07WitnessC1a'
$expected='S-1-5-80-3258346878-484105850-1210565807-3595492559-4255740827'
$trusted=@('S-1-5-18','S-1-5-32-544')
function IsBuildLeaf([string]$exe) {
 $p=Split-Path -Path $exe -Parent
 $a=Get-Acl -LiteralPath $p
 $r=@($a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]))
 $f=Get-Acl -LiteralPath $exe
 $fr=@($f.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]))
 return ($a.AreAccessRulesProtected -and $a.GetOwner([Security.Principal.SecurityIdentifier]).Value -in $trusted -and
  $r.Count -eq 2 -and @($r | Where-Object {$_.IdentityReference.Value -notin $trusted -or $_.AccessControlType -ne 'Allow' -or [int]$_.FileSystemRights -ne 2032127}).Count -eq 0 -and
  $fr.Count -eq 2 -and @($fr | Where-Object {$_.IdentityReference.Value -notin $trusted -or $_.AccessControlType -ne 'Allow' -or [int]$_.FileSystemRights -ne 2032127}).Count -eq 0)
}
Check 'f1_digest' { (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -ceq '06E571BABF8C73793FF7128DA4A89173951016E6C4F227440FE9D699D0A04C6B' }
Check 'c1a_digest' { (Get-FileHash -LiteralPath $c -Algorithm SHA256).Hash -ceq '48C50EBBD37E5AA95B7E754EC5AA261DE25B346C11459C3101D7F0D10498D7AE' }
Check 'f1_build_acl' { IsBuildLeaf $f }
Check 'c1a_build_acl' { IsBuildLeaf $c }
Check 'literal_paths_nonreparse' {
 $p=@('C:\','C:\ProgramData',$root,(Split-Path $f -Parent),(Split-Path $c -Parent),$f,$c)
 @(Get-Item -LiteralPath $p -Force | Where-Object {$_.Attributes -band [IO.FileAttributes]::ReparsePoint}).Count -eq 0
}
Check 'both_lab_users_disabled' {
 $u=@(Get-LocalUser -Name DFW07Exec01,DFW07Cust01)
 $u.Count -eq 2 -and @($u|Where-Object Enabled).Count -eq 0
}
Check 'secondary_logon_running' { (Get-Service -Name seclogon).Status -eq 'Running' }
$sc="$env:windir\System32\sc.exe"
Check 'service_name_sid_matches' {
 $out=& $sc showsid $svc
 $ec=$LASTEXITCODE
 $sid=[regex]::Matches(($out -join [Environment]::NewLine),'S-1-5-80(?:-[0-9]+){5}')
 $ec -eq 0 -and $sid.Count -eq 1 -and $sid[0].Value -ceq $expected
}
Check 'service_name_unregistered' {
 $null=& $sc query $svc
 $LASTEXITCODE -eq 1060
}
Check 'intended_publication_paths_absent' {
 -not (Test-Path -LiteralPath "$root\Publish-Life-F1-01") -and -not (Test-Path -LiteralPath "$root\Publish-Witness-C1a-01")
}
Check 'umci_not_enforcing' {
 $g=Get-CimInstance -Namespace 'root\Microsoft\Windows\DeviceGuard' -ClassName Win32_DeviceGuard
 $null -ne $g.UsermodeCodeIntegrityPolicyEnforcementStatus -and $g.UsermodeCodeIntegrityPolicyEnforcementStatus -eq 0
}
[ordered]@{
 schema='q04.native_preflight.v1'; checks=$results.ToArray(); executed_checks=$results.Count
 passed=@($results|Where-Object ok).Count; observer='not_qualified'; final_path_policy='not_evaluated'; native_run=$false
 service_registration=$false; write_authorized=$false; gate='HOLD'
} | ConvertTo-Json -Depth 4 -Compress
exit 79
