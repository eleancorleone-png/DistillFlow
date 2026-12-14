# Execution phase only, separate from preparation. No ACL/account/role changes.
[CmdletBinding(SupportsShouldProcess=$true)]
param([Parameter(Mandatory=$true)][string]$PreparedManifest,
      [Parameter(Mandatory=$true)][string]$Python64,
      [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ApprovedPythonSha256,
      [switch]$RunOneSynthetic,[string]$Scope)
$ErrorActionPreference='Stop'
$manifest=(Resolve-Path -LiteralPath $PreparedManifest).ProviderPath
$d=Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
if($d.schema -ne 'W07_SYNTHETIC_PREP_V1' -or $d.runner_name -ne 'W07Runner' -or !$d.provisioned_only){throw 'STOP: wrong manifest.'}
$root=(Resolve-Path -LiteralPath $d.root).ProviderPath
$base=(Resolve-Path -LiteralPath ([Environment]::GetFolderPath('CommonApplicationData'))).ProviderPath
if((Split-Path -Parent $root) -ne $base -or (Split-Path -Leaf $root) -notmatch '^DistillFlow-W07-Synthetic-[0-9a-f]{32}$'){
 throw 'STOP: root is not an exact generated test location.'
}
$input=Join-Path $root 'input'
$scratch=Join-Path $root 'scratch'
if($manifest -ne (Join-Path $input 'prep.json') -or $d.input -ne $input -or $d.scratch -ne $scratch){
 throw 'STOP: manifest path references disagree.'
}
foreach($x in $root,$input,$scratch,$manifest){
 if((Get-Item -LiteralPath $x).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'STOP: redirected test path.'}
}
$gate=Join-Path $input 'runner_token_gate.py'
if((Get-FileHash -LiteralPath $gate -Algorithm SHA256).Hash -ne 'c1a82dc951c8f2dc573c317e36eceb02fa46d42864ec570fc1bdd20d5752b93e'){throw 'STOP: gate digest mismatch.'}
$u=Get-LocalUser -Name W07Runner -ErrorAction Stop
if(!$u.Enabled -or $u.SID.Value -ne $d.runner_sid){throw 'STOP: exact prepared runner unavailable.'}
$exe=(Resolve-Path -LiteralPath $Python64).ProviderPath
if((Split-Path -Leaf $exe) -ine 'python.exe' -or (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -ne $ApprovedPythonSha256){
 throw 'STOP: approved exact Python executable required.'
}
if(!$RunOneSynthetic){
 [ordered]@{mode='PLAN_ONLY';prepared_manifest_verified=$true;candidate_directories_exist=$true;test_started=$false}|ConvertTo-Json
 return
}
if($Scope -ne 'W07-ORDINARY-SYNTHETIC-RUN-ONCE'){throw 'STOP: separate synthetic execution approval required.'}
if(!$PSCmdlet.ShouldProcess($root,'Run one synthetic test as W07Runner using alternate user logon (not elevation)')){return}
$cred=Get-Credential -UserName "$env:COMPUTERNAME\W07Runner" -Message 'Enter the W07Runner password locally. It will not be saved or sent to Dot.'
if($null -eq $cred -or $cred.UserName -ine "$env:COMPUTERNAME\W07Runner"){throw 'STOP: exactly W07Runner required.'}
$lock=Join-Path $root 'attempt.once'
$f=[IO.File]::Open($lock,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
$f.Dispose()
$stdout=Join-Path $root 'runner-stdout.json'
$stderr=Join-Path $root 'runner-stderr.txt'
if((Test-Path -LiteralPath $stdout) -or (Test-Path -LiteralPath $stderr)){throw 'STOP: existing evidence; no rerun.'}
try{
 $proc=Start-Process -FilePath $exe -ArgumentList @('-I','-B',('"'+$gate+'"')) -WorkingDirectory $scratch -Credential $cred -LoadUserProfile -UseNewEnvironment -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
 if(!$proc.WaitForExit(120000)){throw 'HOLD: runner outcome unknown; do not kill or issue a second run.'}
 $code=$proc.ExitCode
 if($code -ne 0){throw "HOLD: synthetic test exit $code. Preserve logs and do not rerun."}
 $r=Get-Content -LiteralPath $stdout -Raw | ConvertFrom-Json
 if($r.test_exit -ne 0 -or $r.result.BR004 -ne 'PASS' -or !$r.token.exact_runner_sid -or !$r.token.non_elevated -or $r.token.admin_sid_present -or $r.token.sensitive_privilege_present){
  throw 'HOLD: launcher exit is not a valid worker result.'
 }
 [ordered]@{scope='ORDINARY_SYNTHETIC_ONLY';exit=$code;stdout_sha256=(Get-FileHash -LiteralPath $stdout).Hash;
  stderr_sha256=(Get-FileHash -LiteralPath $stderr).Hash;receipt=$r;trusted_independent_domain=$false}|ConvertTo-Json -Depth 8
}
finally{
 if($null -ne $cred){$cred.Password.Dispose()}
}
