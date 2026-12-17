#requires -Version 7.0
[CmdletBinding()]
param(
 [Parameter(Mandatory,Position=0)][string]$Kit,
 [Parameter(Mandatory,Position=1)][string]$OuterPin,
 [Parameter(Mandatory,Position=2)][string]$InnerPin,
 [Parameter(Mandatory,Position=3)][string]$InstallerPin,
 [Parameter(Mandatory,Position=4)][string]$Scratch,
 [Parameter(Mandatory,Position=5)][string]$PythonExe,
 [Parameter(Mandatory,Position=6)][string]$SourceCommit,
 [Parameter(Position=7)][string]$FirstPlanWitness = '',
 [Parameter()][string]$IntentFirstUseWitness = ''
)
# CI-only witness. Invoke in ordinary-account worker via absolute pwsh.exe,
# -NoProfile -NonInteractive -File; outer harness independently checks token.
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if (!$IsWindows) { throw 'WINDOWS_REQUIRED' }
$who=[Security.Principal.WindowsIdentity]::GetCurrent()
try {
 $wp=[Security.Principal.WindowsPrincipal]::new($who)
 if ($wp.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {throw 'ORDINARY_TOKEN_REQUIRED'}
} finally { $who.Dispose() }
function Need([bool]$ok,[string]$tag) { if (!$ok) { throw $tag } }
foreach ($v in @($OuterPin,$InnerPin,$InstallerPin)) {
 Need ($v -cmatch '^[a-f0-9]{64}$') 'BAD_FIXED_PIN'
}
Need ($SourceCommit -cmatch '^[a-f0-9]{40}$') 'BAD_FIXED_SOURCE'
foreach ($v in @($Kit,$Scratch,$PythonExe)) {
 Need ([IO.Path]::IsPathFullyQualified($v) -and $v -match '^[A-Za-z]:\\') 'ABSOLUTE_LOCAL_FIXTURE_REQUIRED'
}
if ($FirstPlanWitness) {
 $expectedWitness=Join-Path $PSScriptRoot 'check_personal_cloud_kit_first_plan.py'
 Need ([IO.Path]::IsPathFullyQualified($FirstPlanWitness) -and
       [StringComparer]::OrdinalIgnoreCase.Equals($FirstPlanWitness,$expectedWitness)) 'FIRST_PLAN_WITNESS_SCOPE'
 $witnessItem=Get-Item -LiteralPath $FirstPlanWitness
 Need (!$witnessItem.PSIsContainer -and (($witnessItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0)) 'FIRST_PLAN_WITNESS_FILE_KIND'
}
if ($IntentFirstUseWitness) {
 Need (!$FirstPlanWitness) 'KIT_WITNESS_MODES_MUTUALLY_EXCLUSIVE'
 $expected=Join-Path $PSScriptRoot 'check_personal_cloud_kit_intent_first_use.py'
 Need ([IO.Path]::IsPathFullyQualified($IntentFirstUseWitness) -and
       [StringComparer]::OrdinalIgnoreCase.Equals($IntentFirstUseWitness,$expected)) 'INTENT_FIRST_USE_WITNESS_SCOPE'
 $item=Get-Item -LiteralPath $IntentFirstUseWitness
 Need (!$item.PSIsContainer -and (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0)) 'INTENT_FIRST_USE_WITNESS_FILE_KIND'
}
$kitEntry=Get-Item -LiteralPath $Kit
$scratchEntry=Get-Item -LiteralPath $Scratch
$pythonEntry=Get-Item -LiteralPath $PythonExe
foreach ($entry in @($kitEntry,$scratchEntry,$pythonEntry)) {
 Need (($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) 'UNEXPECTED_LOCAL_FIXTURE_ALIAS'
}
Need (!$kitEntry.PSIsContainer -and $scratchEntry.PSIsContainer -and !$pythonEntry.PSIsContainer) 'BAD_FIXTURE_FILE_KIND'
$Kit=$kitEntry.FullName; $PythonExe=$pythonEntry.FullName
$base=Join-Path $scratchEntry.FullName ('df-kit-011-' + [guid]::NewGuid().ToString('N'))
$null=[IO.Directory]::CreateDirectory($base)
$memberNames=@('INSTALL.md','bundle_installer.py','distillflow-product.zip','kit-manifest.json')

function Native-Sha([string]$name) {
 (Get-FileHash -Algorithm SHA256 -LiteralPath $name).Hash.ToLowerInvariant()
}

function Test-EmbeddedPins([string]$product,[string]$installer,[string]$inner,[string]$installerPin) {
 ((Native-Sha $product) -ceq $inner) -and ((Native-Sha $installer) -ceq $installerPin)
}
function Change-Pin([string]$pin) {
 if ($pin[0] -ceq '0') { return ('1'+$pin.Substring(1)) }
 '0'+$pin.Substring(1)
}

function Expand-VerifiedFixture([string]$archive,[string]$expected,[string]$output) {
 if ((Native-Sha $archive) -cne $expected) { return $false }
 # Nothing from the ZIP is parsed until its independently pinned native SHA.
 Need (!(Test-Path -LiteralPath $output)) 'EXTRACTION_PATH_ALREADY_PRESENT'
 $zip=[IO.Compression.ZipFile]::OpenRead($archive)
 try {
  Need ($zip.Entries.Count -eq 4) 'OUTER_MEMBER_COUNT'
  $seen=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
  foreach ($e in $zip.Entries) {
   Need (($memberNames -ccontains $e.FullName) -and ($e.Name -ceq $e.FullName) -and
         $seen.Add($e.FullName)) 'OUTER_MEMBER_SCOPE'
  }
 } finally {$zip.Dispose()}
 [IO.Compression.ZipFile]::ExtractToDirectory($archive,$output)
 foreach ($name in $memberNames) {
  $x=Get-Item -LiteralPath (Join-Path $output $name)
  Need (!$x.PSIsContainer -and (($x.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0)) 'OUTER_FILE_SCOPE'
 }
 return $true
}

function Invoke-FixturePython([string[]]$arguments) {
 $s=[Diagnostics.ProcessStartInfo]::new()
 $s.FileName=$PythonExe
 $s.WorkingDirectory=$base
 $s.UseShellExecute=$false
 $s.RedirectStandardInput=$true; $s.RedirectStandardOutput=$true; $s.RedirectStandardError=$true
 $s.Environment.Clear()
 foreach ($name in @('SystemRoot','WINDIR','SystemDrive')) {
  $v=[Environment]::GetEnvironmentVariable($name)
  if ($v) { $s.Environment[$name]=$v }
 }
 $s.Environment['PATH']=$empty
 $s.Environment['TEMP']=$temp
 $s.Environment['TMP']=$temp
 $s.Environment['HOME']=$fakeHome
 $s.Environment['USERPROFILE']=$fakeHome
 $s.Environment['LOCALAPPDATA']=$fakeHome
 foreach ($arg in (@('-I','-B','-S') + $arguments)) { $s.ArgumentList.Add($arg) }
 $proc=[Diagnostics.Process]::Start($s)
 try {
  $proc.StandardInput.Close()
  $out=$proc.StandardOutput.ReadToEndAsync()
  $err=$proc.StandardError.ReadToEndAsync()
  if (!$proc.WaitForExit(120000)) { $proc.Kill($true); throw 'FIXTURE_PYTHON_TIMEOUT' }
  Need ($out.Wait(5000) -and $err.Wait(5000)) 'FIXTURE_PYTHON_OUTPUT_INCOMPLETE'
  @{rc=$proc.ExitCode; out=$out.Result; err=$err.Result}
 } finally { $proc.Dispose() }
}

function Output-Json([hashtable]$result,[string]$tag) {
 Need ($result.rc -eq 0 -and $result.out.Length -gt 0 -and $result.out.Length -lt 262144 -and
       !$result.err) $tag
 $result.out | ConvertFrom-Json -AsHashtable
}

try {
 $p=$base
 while ($p) {
  Need (!(Test-Path -LiteralPath (Join-Path $p '.git'))) 'EXPECTED_OUTSIDE_CHECKOUT'
  $p=[IO.Directory]::GetParent($p)
  if ($p) { $p=$p.FullName }
 }
 $empty=Join-Path $base 'no-search'
 $temp=Join-Path $base 'temp'
 $fakeHome=Join-Path $base 'profile'
 foreach ($p in @($empty,$temp,$fakeHome)) {$null=[IO.Directory]::CreateDirectory($p)}
 $env:PATH=$empty
 Remove-Item Env:PYTHONPATH,Env:PYTHONHOME -ErrorAction SilentlyContinue
 Need (!(Get-Command git -CommandType Application -ErrorAction SilentlyContinue)) 'GIT_MUST_NOT_BE_ON_CONSUMER_PATH'

 $workspace=Join-Path $base 'workspace'
 $wrongDir=Join-Path $base 'wrong-pin-extracted'
 $changedDir=Join-Path $base 'changed-extracted'
 $wrongPin='0'+$OuterPin.Substring(1)
 if ($wrongPin -ceq $OuterPin) {$wrongPin='1'+$OuterPin.Substring(1)}
 Need (!(Expand-VerifiedFixture $Kit $wrongPin $wrongDir)) 'WRONG_PIN_DID_NOT_HOLD'
 Need (!(Test-Path -LiteralPath $wrongDir) -and !(Test-Path -LiteralPath $workspace)) 'WRONG_PIN_CHANGED_WORKSPACE'
 $changed=Join-Path $base 'changed.zip'
 [IO.File]::Copy($Kit,$changed)
 $edit=[IO.File]::Open($changed,[IO.FileMode]::Append,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try { $edit.WriteByte(0) } finally {$edit.Dispose()}
 Need (!(Expand-VerifiedFixture $changed $OuterPin $changedDir)) 'ALTERED_OUTER_DID_NOT_HOLD'
 Need (!(Test-Path -LiteralPath $changedDir) -and !(Test-Path -LiteralPath $workspace)) 'ALTERED_OUTER_CHANGED_WORKSPACE'

 $image=Join-Path $base 'extracted'
 Need (Expand-VerifiedFixture $Kit $OuterPin $image) 'INDEPENDENT_OUTER_PIN_MISMATCH'
 $installer=Join-Path $image 'bundle_installer.py'
 $product=Join-Path $image 'distillflow-product.zip'
 $manifest=Get-Content -Raw -LiteralPath (Join-Path $image 'kit-manifest.json') | ConvertFrom-Json -AsHashtable
 Need (($manifest['schema'] -ceq 'DF-PERSONAL-CLOUD-INSTALL-KIT/1') -and
       ($manifest['candidate_commit'] -ceq $SourceCommit) -and
       ($manifest['inner_sha256'] -ceq $InnerPin) -and
       ($manifest['package_label'] -cmatch '^distillflow-personal-cloud@[0-9]+\.[0-9]+\.[0-9]+$') -and
       ($manifest['members'].Count -eq 3)) 'OUTER_MANIFEST_SCOPE'
 foreach ($name in @('INSTALL.md','bundle_installer.py','distillflow-product.zip')) {
  $x=Get-Item -LiteralPath (Join-Path $image $name)
  Need (($manifest['members'][$name]['bytes'] -eq $x.Length) -and
        ($manifest['members'][$name]['sha256'] -ceq (Native-Sha $x.FullName))) 'OUTER_MANIFEST_MEMBER_MISMATCH'
 }
 if ($FirstPlanWitness -or $IntentFirstUseWitness) {
  Need (!(Test-EmbeddedPins $product $installer (Change-Pin $InnerPin) $InstallerPin)) 'WRONG_INNER_PIN_PASSED_NATIVE_GATE'
  Need (!(Test-EmbeddedPins $product $installer $InnerPin (Change-Pin $InstallerPin))) 'WRONG_INSTALLER_PIN_PASSED_NATIVE_GATE'
  Need (!(Test-Path -LiteralPath $workspace)) 'WRONG_EMBEDDED_PIN_CHANGED_WORKSPACE'
 }
 Need (Test-EmbeddedPins $product $installer $InnerPin $InstallerPin) 'EMBEDDED_ASSET_PIN_MISMATCH'
 # No Python invocation in this shell before both native barriers above.
 $v=Output-Json (Invoke-FixturePython @($installer,'verify',$product,'--sha256',$InnerPin)) 'SHIPPED_VERIFY_FAILED'
 Need ($v['status'] -ceq 'VERIFIED_NOT_INSTALLED') 'SHIPPED_VERIFY_NOT_CONFIRMED'
 $null=[IO.Directory]::CreateDirectory($workspace)
 $i=Output-Json (Invoke-FixturePython @($installer,'init-workspace',$workspace)) 'SHIPPED_INIT_FAILED'
 Need ($i['status'] -ceq 'WORKSPACE_READY') 'SHIPPED_INIT_NOT_CONFIRMED'
 $publish=Output-Json (Invoke-FixturePython @($installer,'install',$product,'--sha256',$InnerPin,'--workspace',$workspace)) 'SHIPPED_INSTALL_FAILED'
 $label=$manifest['package_label']
 Need (($publish['status'] -ceq 'FILES_INSTALLED_NOT_EXECUTED') -and
       ($publish['sha256'] -ceq $InnerPin) -and ($publish['workspace_relative_path'] -ceq $label)) 'SHIPPED_INSTALL_NOT_CONFIRMED'
 $target=Join-Path $workspace $label
 $doctor=Output-Json (Invoke-FixturePython @((Join-Path $target 'preview/launch.py'),'doctor')) 'INSTALLED_DOCTOR_FAILED'
 Need (($doctor.Count -eq 2) -and ($doctor['status'] -ceq 'INSTALLED_SOURCE_CONSISTENT') -and
       ($doctor['scope'] -ceq 'INSTALLED_SOURCE_RECORD_ONLY')) 'INSTALLED_DOCTOR_NOT_CONFIRMED'
 $installedProvenance=Get-Content -Raw -LiteralPath (Join-Path $target 'SOURCE-PROVENANCE.json') | ConvertFrom-Json -AsHashtable
 Need ($installedProvenance['candidate_commit'] -ceq $SourceCommit) 'INSTALLED_SOURCE_NOT_FIXED'
 $firstPlan=$null
 if ($FirstPlanWitness) {
  # This is the same already verified product directory and ordinary account;
  # the witness is protected CI input, not part of, or code from, the kit.
  $planProcess=Invoke-FixturePython @($FirstPlanWitness,$target,$temp,$SourceCommit,$InnerPin)
  if ($planProcess.rc -ne 0 -or $planProcess.err -or $planProcess.out.Length -gt 20000) {
   $reason='FIRST_PLAN_WITNESS_UNAVAILABLE'
   if ($planProcess.out.Length -gt 0 -and $planProcess.out.Length -le 4000) {
    try {
     $negativePlan=$planProcess.out | ConvertFrom-Json -AsHashtable
     if ($negativePlan['status'] -ceq 'HOLD' -and
         $negativePlan['reason'] -cmatch '^FIRST_PLAN_[A-Z_0-9]{3,62}\z' ) { $reason=$negativePlan['reason'] }
    } catch {}
   }
   [ordered]@{status='HOLD';reason=$reason;release=$false} | ConvertTo-Json -Compress
   exit 2
  }
  $firstPlan=Output-Json $planProcess 'FIRST_PLAN_BAD_PROCESS_OUTPUT'
  Need (($firstPlan['status'] -ceq 'INSTALLED_W14_OFFLINE_KIT_FIRST_PLAN_PASS') -and
        ($firstPlan['candidate_commit'] -ceq $SourceCommit) -and
        ($firstPlan['bundle_sha256'] -ceq $InnerPin) -and
        ($firstPlan['package_label'] -ceq $label) -and
        ($firstPlan['approved_file_snapshots'] -eq 2) -and
        ($firstPlan['native_file_receipt_sha256'].Count -eq 2) -and
        ($firstPlan['fixture_sha256'] -ceq '8c380f59e141443652bd7a040eece19332337bb23b449e8c6e3b72639bda0483') -and
        (($firstPlan['launcher_verbs_exercised'] -join ',') -ceq 'prepare,preview,fixture-plan') -and
        ($firstPlan['first_plan_scope'] -ceq 'same_ordinary_kit_install_before_cleanup') -and
        ($firstPlan['no_observed_transactions_or_source_writes'] -ceq $true) -and
        ($firstPlan['formal_acceptance'] -ceq $false) -and ($firstPlan['release'] -ceq $false) -and
        ($firstPlan['negative_cases'].Count -eq 5)) 'FIRST_PLAN_EVIDENCE_NOT_BOUND'
 }
 $intentUse=$null
 if ($IntentFirstUseWitness) {
  # Same already verified installed product directory and ordinary account.
  # New mode does not call the 019 first-plan script.
  $useProcess=Invoke-FixturePython @($IntentFirstUseWitness,$target,$temp,$SourceCommit,$InnerPin)
  if ($useProcess.rc -ne 0 -or $useProcess.err -or $useProcess.out.Length -gt 20000) {
   $reason='INTENT_FIRST_USE_WITNESS_UNAVAILABLE'
   if ($useProcess.out.Length -gt 0 -and $useProcess.out.Length -le 4000) {
    try {
     $negativeUse=$useProcess.out | ConvertFrom-Json -AsHashtable
     if ($negativeUse['status'] -ceq 'HOLD' -and
         $negativeUse['reason'] -cmatch '^INTENT_FIRST_USE_[A-Z_0-9]{3,58}\z') {
      $reason=$negativeUse['reason']
     }
    } catch {}
   }
   [ordered]@{status='HOLD';reason=$reason;release=$false} | ConvertTo-Json -Compress
   exit 2
  }
  $intentUse=Output-Json $useProcess 'INTENT_FIRST_USE_BAD_PROCESS_OUTPUT'
  Need (($intentUse['status'] -ceq 'INSTALLED_W14_OFFLINE_KIT_INTENT_FIRST_USE_PASS') -and
        ($intentUse['candidate_commit'] -ceq $SourceCommit) -and
        ($intentUse['bundle_sha256'] -ceq $InnerPin) -and
        ($intentUse['package_label'] -ceq $label) -and
        ($intentUse['first_use_scope'] -ceq 'same_ordinary_kit_install_before_cleanup') -and
        (($intentUse['launcher_verbs_exercised'] -join ',') -ceq 'prepare,preview') -and
        ($intentUse['pins_retained_outside_selected_spec'] -ceq $true) -and
        ($intentUse['native_file_receipt_sha256'] -cmatch '^[a-f0-9]{64}\z') -and
        ($intentUse['manifest_sha256'] -cmatch '^[a-f0-9]{64}\z') -and
        ($intentUse['edit_intent_sha256'] -cmatch '^[a-f0-9]{64}\z') -and
        ($intentUse['manifest_sha256'] -cne $intentUse['edit_intent_sha256']) -and
        ($intentUse['independent_intent_pin_verified'] -ceq $true) -and
        ($intentUse['no_written_b_preview'] -ceq $true) -and
        ($intentUse['task_only_copy_b_held'] -ceq $true) -and
        ($intentUse['observed_late_calls_in_installed_direct_preview'] -eq 0) -and
        ($intentUse['provider_dispatch'] -ceq $false) -and
        ($intentUse['formal_acceptance'] -ceq $false) -and ($intentUse['release'] -ceq $false)
       ) 'INTENT_FIRST_USE_EVIDENCE_NOT_BOUND'
 }
 $marker=Join-Path $target '.fixture-no-replace'
 [IO.File]::WriteAllText($marker,'fixture-do-not-overwrite')
 $again=Invoke-FixturePython @($installer,'install',$product,'--sha256',$InnerPin,'--workspace',$workspace)
 Need ($again.rc -eq 2 -and $again.err.Length -lt 4096) 'EXISTING_INSTALL_NOT_REFUSED'
 $hold=$again.err | ConvertFrom-Json -AsHashtable
 Need (($hold['status'] -ceq 'HOLD') -and ($hold['reason'] -cmatch 'not overwritten') -and
       ([IO.File]::ReadAllText($marker) -ceq 'fixture-do-not-overwrite')) 'EXISTING_INSTALL_NOT_PRESERVED'
 $saved=Get-Content -Raw -LiteralPath (Join-Path $target 'bundle-manifest.json') | ConvertFrom-Json -AsHashtable
 Need (($saved['sha256'] -ceq $InnerPin) -and ($saved['workspace_relative_path'] -ceq $label)) 'INSTALLED_RECORD_CHANGED'
 $evidence=[ordered]@{status='INSTALLED_W14_OFFLINE_INSTALL_KIT_PASS';platform='windows';
   ordinary_windows_token_proof='OUTER_INSTALL_HARNESS';candidate_commit=$SourceCommit;
   outer_sha256=$OuterPin;inner_sha256=$InnerPin;shipped_installer_sha256=$InstallerPin;
   outer_check='native_Get-FileHash_before_archive_open_or_python';wrong_pin_and_altered_zip_blocked_before_extract=$true;
   ordinary_no_checkout_or_git_path=$true;shipped_installer_used=$true;local_doctor='INSTALLED_SOURCE_CONSISTENT';
   same_version_no_overwrite=$true;formal_acceptance=$false;owner_machine='not_run'}
 if ($FirstPlanWitness) {
  $evidence['first_plan']=$firstPlan
 }
 if ($IntentFirstUseWitness) { $evidence['intent_first_use']=$intentUse }
 if ($FirstPlanWitness -or $IntentFirstUseWitness) {
  $evidence['wrong_inner_or_installer_pin_blocked_at_native_gate']=$true
 }
 $evidence | ConvertTo-Json -Depth 10 -Compress
} finally {
 if (Test-Path -LiteralPath $base) { Remove-Item -LiteralPath $base -Force -Recurse }
}
