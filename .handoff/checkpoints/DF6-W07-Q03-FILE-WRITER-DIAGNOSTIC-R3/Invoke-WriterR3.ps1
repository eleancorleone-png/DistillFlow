[CmdletBinding()]
param(
 [switch]$ApplyOne,[string]$ApprovedBatch,[string]$ImagePath,
 [switch]$ExclusiveSlotConfirmed
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$expected='210212D74443ADD712E990F1FB59C4BB21C7C3BA4DE56BCB4DB59661A251172A'
if(!$ApplyOne){
 [ordered]@{mode='PLAN_ONLY';image_sha256=$expected;effects=$false;armed=$false;etw_starts_max=1;requires='separate approval, exclusive slot, inherited sibling positive control'} | ConvertTo-Json -Compress
 return
}
if(!$ExclusiveSlotConfirmed -or $ApprovedBatch -notmatch '^[0-9a-f]{32}$'){throw 'Exact separately approved batch and exclusive slot required'}
if($PSVersionTable.PSVersion.Major -lt 7){throw 'PowerShell 7 required'}
$here=Split-Path -LiteralPath $PSCommandPath
$helper=Join-Path (Split-Path -LiteralPath $here) 'DF6-W07-Q03-FILE-WRITER-DIAGNOSTIC-R2\Exact-FileAuditObservation.ps1'
. $helper
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
if(!([Security.Principal.WindowsPrincipal]::new($identity)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Admitted diagnostic token required'}
$img=Get-Item -LiteralPath $ImagePath -Force
$base=Get-Item -LiteralPath $env:USERPROFILE -Force
if($base.FullName -notmatch '^[A-Za-z]:\\Users\\[A-Za-z0-9_. -]+$' -or $img.PSIsContainer -or
 ($img.Attributes -band [IO.FileAttributes]::ReparsePoint) -or ($base.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Local nonredirected workspace and exact image required'}
if((Get-FileHash -LiteralPath $img.FullName -Algorithm SHA256).Hash -ne $expected){throw 'Candidate image hash mismatch'}
$root=Join-Path $base.FullName ('DF-Q03-WriterR3-'+$ApprovedBatch)
$fixture=Join-Path $root 'isolated'
$control=Join-Path $fixture 'sibling-control'
$bin=Join-Path $control 'known-control.etl'
$etlDir=Join-Path $fixture ('q03-seq-'+$ApprovedBatch)
$etl=Join-Path $etlDir 'probe.etl'
$id='{0CCE921D-69AE-11D9-BED3-505054503030}'
$audit=Join-Path $env:SystemRoot 'System32\auditpol.exe'
$sections=[Security.AccessControl.AccessControlSections]'Owner,Group,Access'
$aclAudit=[Security.AccessControl.AccessControlSections]::Audit
$world=[Security.Principal.SecurityIdentifier]::new('S-1-1-0')
$write=[Security.AccessControl.FileSystemRights]'WriteData,AppendData'
$rule=[Security.AccessControl.FileSystemAuditRule]::new($world,$write,[Security.AccessControl.InheritanceFlags]'ContainerInherit,ObjectInherit',[Security.AccessControl.PropagationFlags]::InheritOnly,[Security.AccessControl.AuditFlags]::Success)
function Read-Audit {
 $rows=@((& $audit /get "/subcategory:$id" /r 2>&1)|Where-Object {$_ -match '0CCE921D-69AE-11D9-BED3-505054503030'})
 if($LASTEXITCODE -ne 0 -or $rows.Count -ne 1){throw 'Audit state unreadable'}
 $m=[regex]::Match([string]$rows[0],'\{?0CCE921D-69AE-11D9-BED3-505054503030\}?"?,(?<s>.*)$','IgnoreCase')
 if(!$m.Success){throw 'Audit state unrecognized'}
 $s=$m.Groups['s'].Value
 if($s -match '无审核|不审核|No Auditing'){return 'disabled'}
 $a=$s -match '成功|Success';$b=$s -match '失败|Failure'
 if($a -and $b){return 'both'}
 if($a){return 'success'}
 if($b){return 'failure'}
 throw 'Audit state unrecognized'
}
function Has-InheritedRule([string]$Path){
 $a=Get-Acl -LiteralPath $Path -Audit
 $matchesFound=@($a.GetAuditRules($true,$true,[Security.Principal.SecurityIdentifier])|Where-Object {
  $_.IsInherited -and $_.IdentityReference.Value -eq $world.Value -and
  ($_.FileSystemRights -band $write) -eq $write -and ($_.AuditFlags -band [Security.AccessControl.AuditFlags]::Success) -and
  !($_.PropagationFlags -band [Security.AccessControl.PropagationFlags]::InheritOnly)
 })
 return $matchesFound.Count -gt 0
}
function Exact-Events([string[]]$Names,[DateTimeOffset]$Lo,[DateTimeOffset]$Hi){
 $query=New-W07FileAuditXPath -ExactPaths $Names -FromUtc $Lo -ThroughUtc $Hi
 try{
  $returned=@(Get-WinEvent -LogName Security -FilterXPath $query -MaxEvents 33 -ErrorAction Stop)
 }catch{
  if($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*'){return}
  throw
 }
 if($returned.Count -ge 33){throw 'Exact query bound exceeded'}
 foreach($record in $returned){
  [xml]$doc=$record.ToXml()
  $kv=@{}
  foreach($entry in $doc.SelectNodes("/*[local-name()='Event']/*[local-name()='EventData']/*[local-name()='Data']")){
   $key=$entry.GetAttribute('Name')
   if($kv.ContainsKey($key)){throw 'Duplicate event field'}
   $kv[$key]=$entry.InnerText
  }
  if($kv['ObjectName'] -cin $Names -and $kv['ObjectType'] -ceq 'File' -and
      $kv['AccessMask'] -match '^0x[0-9A-Fa-f]{1,8}$' -and ([Convert]::ToUInt32($kv['AccessMask'].Substring(2),16) -band 6)){
   [pscustomobject]@{sid=$kv['SubjectUserSid'];pid=$kv['ProcessId'];image=$kv['ProcessName'];xml=$record.ToXml()}
  }
 }
}
$lock=[Threading.Mutex]::new($false,'Global\DistillFlow-W07-FileAuditChange-R1')
$held=$false;$auditAttempt=$false;$saclAttempt=$false;$started=$false
$policyRestored=$true;$saclRestored=$true;$pos=0;$eventCount=$null;$runExit=$null;$status='PREFLIGHT_HOLD'
$orig=$null;$daclBefore=$null;$p=$null;$out=$null;$stderr=$null;$imageHold=$null;$phase='preflight'
try{
 try{$held=$lock.WaitOne(0)}catch [Threading.AbandonedMutexException]{$held=$true;throw 'Audit mutex orphaned: no replay'}
 if(!$held -or (Read-Audit) -ne 'disabled' -or (Test-Path -LiteralPath $root)){throw 'Audit busy, nonbaseline, or nonce already attempted'}
 $null=New-Item -Path $root -ItemType Directory
 $null=New-Item -Path $fixture -ItemType Directory
 $orig=Get-Acl -LiteralPath $fixture -Audit
 $daclBefore=$orig.GetSecurityDescriptorSddlForm($sections)
 $a=Get-Acl -LiteralPath $fixture -Audit
 $a.AddAuditRule($rule)
 $saclAttempt=$true
 Set-Acl -LiteralPath $fixture -AclObject $a
 if((Get-Acl -LiteralPath $fixture).GetSecurityDescriptorSddlForm($sections) -ne $daclBefore){throw 'Fixture DACL changed'}
 $null=New-Item -Path $control -ItemType Directory
 $v=@(Get-CimInstance -ClassName Win32_Volume -Filter ("DriveLetter='"+$bin.Substring(0,2)+"'"))
 if($v.Count -ne 1 -or $v[0].DeviceID -notmatch '^\\\\\?\\Volume\{[0-9a-fA-F-]{36}\}\\$'){throw 'Unique volume unconfirmed'}
 $vol=$v[0].DeviceID.TrimEnd('\')+$bin.Substring(2)
 $binNames=@($bin,('\??\'+$bin),$vol,('\??\'+$vol.Substring(4)))
 $proc=[Diagnostics.Process]::GetCurrentProcess()
 $pidHex='0x{0:x}' -f $PID
 $phase='short_audit'
 $auditDeadline=[Diagnostics.Stopwatch]::StartNew()
 $auditAttempt=$true
 & $audit /set "/subcategory:$id" /success:enable | Out-Null
 if($LASTEXITCODE -ne 0 -or (Read-Audit) -ne 'success'){throw 'Success-only audit not confirmed'}
 $cLo=[DateTimeOffset]::UtcNow
 $file=[IO.File]::Open($bin,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{
  $bytes=[Text.Encoding]::ASCII.GetBytes('W07 R3 ordinary sibling control')
  $file.Write($bytes,0,$bytes.Length);$file.Flush($true)
 }finally{$file.Dispose()}
 $cHi=[DateTimeOffset]::UtcNow
 if(!(Has-InheritedRule $bin)){throw 'Sibling did not inherit write audit'}
 do {
  $matching=@(Exact-Events $binNames ($cLo.AddMilliseconds(-10)) ($cHi.AddMilliseconds(100)) | Where-Object {
   $_.sid -eq $identity.User.Value -and $_.pid -eq $pidHex -and
   [IO.Path]::GetFileName($_.image) -eq [IO.Path]::GetFileName($proc.MainModule.FileName)
  })
  $pos=$matching.Count
  if($pos -eq 0 -and $auditDeadline.ElapsedMilliseconds -lt 2500){Start-Sleep -Milliseconds 150}
 }while($pos -eq 0 -and $auditDeadline.ElapsedMilliseconds -lt 2500)
 if($pos -lt 1 -or $auditDeadline.ElapsedMilliseconds -ge 3000){throw 'Inherited sibling 4663 not validated in budget; no ETW start'}
 ConvertTo-Json -InputObject @($matching|ForEach-Object xml) -Compress | Set-Content -LiteralPath (Join-Path $root 'sibling-event.private.json') -Encoding UTF8
 $imageHold=[IO.File]::Open($img.FullName,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
 if((Get-FileHash -InputStream $imageHold -Algorithm SHA256).Hash -ne $expected -or $auditDeadline.ElapsedMilliseconds -ge 3000){throw 'Prelaunch held-image hash or time budget failed'}
 $psi=[Diagnostics.ProcessStartInfo]::new()
 $psi.FileName=$img.FullName;$psi.WorkingDirectory=$fixture
 $psi.UseShellExecute=$false;$psi.CreateNoWindow=$true
 $psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
 $psi.ArgumentList.Add('--explicit-synthetic-file-writer-r3');$psi.ArgumentList.Add($ApprovedBatch)
 $phase='start_attempt'
 $p=[Diagnostics.Process]::Start($psi)
 $started=$true
 $ot=$p.StandardOutput.ReadToEndAsync();$et=$p.StandardError.ReadToEndAsync()
 $remaining=10000-[int]$auditDeadline.ElapsedMilliseconds
 if($remaining -le 0 -or !$p.WaitForExit($remaining)){throw 'Runtime outcome unknown; do not kill, retry, or stop by name'}
 $runExit=$p.ExitCode
 if(!$ot.Wait(250) -or !$et.Wait(250)){throw 'Candidate reporting outcome unknown; do not retry'}
 $out=$ot.Result;$stderr=$et.Result
 $status=if($runExit -eq 0){'CAPTURE_EXIT_ZERO_EVIDENCE_PENDING'}else{'CANDIDATE_HOLD_NO_RETRY'}
}catch{
 $status=if($phase -eq 'start_attempt'){'EXECUTION_HELD_NO_RETRY'}elseif($phase -eq 'short_audit'){'INHERITED_CONTROL_OR_ARM_HOLD'}else{'PREFLIGHT_HOLD'}
}finally{
 if($auditAttempt){
  $policyRestored=$false
  try{
   if((Read-Audit) -in @('success','both')){
    & $audit /set "/subcategory:$id" /success:disable | Out-Null
    if($LASTEXITCODE -ne 0){throw 'Audit cleanup failed'}
   }
   $policyRestored=(Read-Audit) -eq 'disabled'
  }catch{$policyRestored=$false}
 }
 if($saclAttempt){
  $saclRestored=$false
  try{
   $current=Get-Acl -LiteralPath $fixture -Audit
   $current.RemoveAuditRuleSpecific($rule)
   Set-Acl -LiteralPath $fixture -AclObject $current
   $after=Get-Acl -LiteralPath $fixture -Audit
   $saclRestored=$after.GetSecurityDescriptorSddlForm($sections) -eq $daclBefore -and
     $after.GetSecurityDescriptorSddlForm($aclAudit) -eq $orig.GetSecurityDescriptorSddlForm($aclAudit)
   foreach($candidate in @($bin,$etl)){if((Test-Path -LiteralPath $candidate) -and (Has-InheritedRule $candidate)){$saclRestored=$false}}
  }catch{$saclRestored=$false}
 }
 if($null -ne $p){$p.Dispose()}
 if($null -ne $imageHold){$imageHold.Dispose()}
 if($held){$lock.ReleaseMutex()}
 $lock.Dispose()
}
if($null -ne $out){
 Set-Content -LiteralPath (Join-Path $root 'native-stdout.private.txt') -Value $out -NoNewline -Encoding UTF8
 Set-Content -LiteralPath (Join-Path $root 'native-stderr.private.txt') -Value $stderr -NoNewline -Encoding UTF8
 if($runExit -eq 0 -and $policyRestored -and $saclRestored){
  try{
   $g=[regex]::Matches($out,'(?m)^held_object_alias_style=\d+ name=([^\r\n]+)\r?$')
   $beg=[regex]::Matches($out,'(?m)^before_start utc_filetime=(\d+)\r?$')
   $end=[regex]::Matches($out,'(?m)^after_stop utc_filetime=(\d+)\r?$')
   if($g.Count -ne 3 -or $beg.Count -ne 1 -or $end.Count -ne 1 -or
      $out -notmatch '(?m)^across_stop_pin=1 .* same_file_id=1 sha256_stable=1 handles_closed=1 etl_sha256='){throw 'Incomplete native identity'}
   $names=@($g|ForEach-Object {
    $path=$_.Groups[1].Value
    if($path -match '^\\\\\?\\[A-Za-z]:\\'){ $path.Substring(4) }else{$path}
   })
   if($etl -notin $names){throw 'Expected fixture path not confirmed'}
   $names=@(($names+@($etl,('\??\'+$etl)))|Select-Object -Unique)
   $lo=[DateTimeOffset][DateTime]::FromFileTimeUtc([long]$beg[0].Groups[1].Value)
   $hi=[DateTimeOffset][DateTime]::FromFileTimeUtc([long]$end[0].Groups[1].Value)
   $observed=@(Exact-Events $names $lo $hi)
   $eventCount=$observed.Count
   if($eventCount){ConvertTo-Json -InputObject @($observed|ForEach-Object xml) -Compress | Set-Content -LiteralPath (Join-Path $root 'etl-events.private.json') -Encoding UTF8}
   $status=if($eventCount){'EXACT_WRITE_ACCESS_OBSERVED_ATTRIBUTION_UNVERIFIED'}else{'NO_EXACT_WRITE_EVENT'}
  }catch{$status='POSTCONDITION_EVIDENCE_HOLD'}
 }
}
if(!$policyRestored -or !$saclRestored){$status='RESTORATION_UNCONFIRMED_NO_RETRY'}
[ordered]@{status=$status;sibling_write_event_count=$pos;native_started=$started;native_exit=$runExit;etl_write_events=$eventCount;writer_attribution='UNVERIFIED';audit_restored=$policyRestored;sacl_restored=$saclRestored;qualification=$false}|ConvertTo-Json -Compress
