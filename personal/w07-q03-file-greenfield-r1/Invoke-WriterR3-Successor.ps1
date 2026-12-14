[CmdletBinding()]
param(
 [switch]$ApplyOne,[string]$ApprovedBatch,[string]$ImagePath,
 [switch]$ExclusiveSlotConfirmed,[switch]$ProbeSlot,[switch]$ProbeNative,
 [string]$SlotAnchor,[string]$SlotAnchorId,[string]$SlotBootBinding,
 [string]$WindowContextPath,[string]$WindowContextSha256,
 [object]$SuccessorBrokerLease
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$expected='17BE0208BC59164F4979EE31E6EEF734DD02A077ACEB8CDB8DB325D52B1D12F0'
if(!$ApplyOne -and !$ProbeSlot -and !$ProbeNative){
 [ordered]@{mode='PLAN_ONLY';image_sha256=$expected;effects=$false;armed=$false;etw_starts_max=1;requires='separate approval, exclusive slot, inherited sibling positive control'} | ConvertTo-Json -Compress
 return
}

if($PSVersionTable.PSVersion -lt [version]'7.5'){throw 'PowerShell 7.5+ required'}
if(@(@($ApplyOne.IsPresent,$ProbeSlot.IsPresent,$ProbeNative.IsPresent)|Where-Object {$_}).Count -ne 1){throw 'One mode at a time'}
function Invoke-W07BinaryPreflight([string]$Path,[string]$ExpectedDigest){
 if(-not ('DistillFlow.W07.NativeClockR3' -as [type])){
 Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
namespace DistillFlow.W07 {
  public static class NativeClockR3 {
    [DllImport("kernel32.dll")] public static extern ulong GetTickCount64();
  }
}
'@
}
function Get-W07NativeTick { return [DistillFlow.W07.NativeClockR3]::GetTickCount64() }

 if(!$Path){throw 'Exact image required for native preflight'}
 $f=Get-Item -LiteralPath $Path -Force
 if($f.PSIsContainer -or ($f.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Native preflight requires regular image'}
 $lockImage=[IO.File]::Open($f.FullName,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
 try{
  if((Get-FileHash -InputStream $lockImage -Algorithm SHA256).Hash -ne $ExpectedDigest){throw 'Native preflight image mismatch'}
  $token=[Guid]::NewGuid().ToString('N')
  $deadline=[DistillFlow.W07.NativeClockR3]::GetTickCount64()+9000
  $exact=[string](& $f.FullName '--no-effect-preflight' $token ([string]$deadline))
  if($LASTEXITCODE -ne 0 -or $exact -cne 'preflight_only=1 deadline_domain=GetTickCount64 fixture_path_valid=1 etw_calls=0 file_effects=0'){throw 'Native preflight did not confirm effect-free readiness'}
 }finally{$lockImage.Dispose()}
}
if($ProbeNative){
 Invoke-W07BinaryPreflight $ImagePath $expected
 [ordered]@{mode='NATIVE_PROBE_ONLY';effects=$false;etw_started=$false;slot_touched=$false}|ConvertTo-Json -Compress
 return
}

if($ApprovedBatch -cnotmatch '^[0-9a-f]{32}$'){throw 'Exact batch token required'}
if($ApplyOne){
 if($null -eq $SuccessorBrokerLease){throw 'SUCCESSOR_BROKER_REQUIRED_BEFORE_ANY_EFFECT'}
 if(!$ExclusiveSlotConfirmed){throw 'Approved actual successor slot required'}
 # Receipt is the Dot's same-batch project-dispatch reservation, not OS-wide isolation.
 if(!$WindowContextPath -or $WindowContextSha256 -notmatch '^[a-fA-F0-9]{64}$'){throw 'Pinned one-time coordination receipt required'}
 $expectedReceipt=Join-Path $env:USERPROFILE ('DF-W07-FileWindow-'+$ApprovedBatch+'\window.private.json')
 if($WindowContextPath -cne $expectedReceipt){throw 'Wrong coordination receipt path'}
 $receiptItem=Get-Item -LiteralPath $WindowContextPath -Force
 if($receiptItem.PSIsContainer -or $receiptItem.Length -gt 4096 -or ($receiptItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -or ($receiptItem.Directory.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Unusable coordination receipt'}
 $windowBytes=[IO.File]::ReadAllBytes($WindowContextPath)
 if([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($windowBytes)) -ne $WindowContextSha256){throw 'Coordination receipt digest mismatch'}
 $window=[Text.UTF8Encoding]::new($false,$true).GetString($windowBytes)|ConvertFrom-Json -DateKind String
 $issue=[DateTimeOffset]::ParseExact($window.issued_at,'o',[Globalization.CultureInfo]::InvariantCulture)
 $ageSeconds=([DateTimeOffset]::UtcNow-$issue).TotalSeconds
 if($window.schema -cne 'W07_FILE_SUCCESSOR_SINGLE_DIAGNOSTIC_WINDOW_V1' -or $window.batch -cne $ApprovedBatch -or
    $window.image_sha256 -ine $expected -or $window.anchor_id -cne $SlotAnchorId -or $window.boot_binding -cne $SlotBootBinding -or
    $window.q02 -cne 'PROJECT_DISPATCH_PARKED' -or $window.q03_rt -cne 'PROJECT_DISPATCH_PARKED' -or
    $window.allowed -cne 'ONE_SYNTHETIC_FILE_AUDIT_AND_ETW' -or $window.expires_seconds -ne 180 -or
    $ageSeconds -lt 0 -or $ageSeconds -gt 180){throw 'Coordination receipt out of scope or stale'}
 if($SlotAnchorId -cnotmatch '^[0-9a-f]{32}$'){throw 'Invalid successor id'}
 $expectedAnchor=Join-Path $env:USERPROFILE ('DF-W07-Isolated-Slot-Candidate-'+$SlotAnchorId+'\w07-etw.slot')
 if($SlotAnchor -cne $expectedAnchor){throw 'Scope requires the admitted successor anchor'}
}
if($SlotAnchorId -cnotmatch '^[0-9a-f]{32}$' -or $SlotBootBinding -cnotmatch '^[0-9a-f]{32}$' -or !$SlotAnchor){throw 'Exact slot inputs required'}
$here=Split-Path -LiteralPath $PSCommandPath
$slotModule=Join-Path (Split-Path -LiteralPath $here) 'DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1\Shared-CaptureSlot.ps1'
$moduleBytes=[IO.File]::ReadAllBytes($slotModule)
$moduleHead=[Text.Encoding]::ASCII.GetBytes(('blob '+$moduleBytes.Length+[char]0))
$moduleHash=[Security.Cryptography.SHA1]::Create()
try{$moduleGit=[Convert]::ToHexString($moduleHash.ComputeHash([byte[]]($moduleHead+$moduleBytes)))}finally{$moduleHash.Dispose()}
if($moduleGit -ne '36AAD1EF9132B0E48E69468327CCCDB337CC237C'){throw 'Pinned capture slot module mismatch'}
. ([scriptblock]::Create([Text.Encoding]::UTF8.GetString($moduleBytes)))
if($ProbeSlot){
 # The synthetic terminal is confined to an explicit one-off fixture root.
 # Do not allow this path to settle an actual journal or an arbitrary path.
 $isolated=Join-Path $env:USERPROFILE ('DF-W07-FileSlotProbe-'+$SlotAnchorId)
 $onlyPath=Join-Path $isolated 'w07-etw.slot'
 if($SlotAnchor -cne $onlyPath){throw 'Probe requires exact synthetic anchor'}
 $lease=Enter-W07CaptureSlot -Anchor $SlotAnchor -ExpectedAnchorId $SlotAnchorId -Lane 'Q03_FILE' -BootBinding $SlotBootBinding -Attempt $ApprovedBatch
 try{
  Complete-W07CaptureSlot $lease {param($heldSlot,$signal) $heldSlot.lane -ceq 'Q03_FILE' -and $heldSlot.attempt -ceq $signal.attempt -and $signal.kind -ceq 'SYNTHETIC_NO_EFFECT_ONLY'} @{attempt=$ApprovedBatch;kind='SYNTHETIC_NO_EFFECT_ONLY'}
  [ordered]@{mode='SLOT_PROBE_ONLY';slot_acquired=$true;slot_settled=$lease.settled;effects=$false;etw_starts=0;audit_changed=$false} | ConvertTo-Json -Compress
 }finally{Exit-W07CaptureSlot $lease}
 return
}
function Assert-SuccessorBrokerLease($Lease,[string]$Anchor,[string]$AnchorId,[string]$Boot,[string]$Batch){
 if($null -eq $Lease -or $Lease.stream -isnot [IO.FileStream] -or !$Lease.stream.CanWrite -or
    $Lease.stream.Name -cne $Anchor -or $Lease.settled -isnot [bool] -or $Lease.settled -or
    $Lease.anchor_id -cne $AnchorId -or $Lease.lane -cne 'Q03_FILE' -or
    $Lease.boot_binding -cne $Boot -or $Lease.attempt -cne $Batch){throw 'SUCCESSOR_BROKER_LEASE_MISMATCH'}
 $journal=Read-W07SlotJournal $Lease.stream $AnchorId
 if($null -eq $journal.active -or $journal.active.lane -cne 'Q03_FILE' -or
    $journal.active.boot_binding -cne $Boot -or $journal.active.attempt -cne $Batch){throw 'SUCCESSOR_DURABLE_HELD_NOT_CONFIRMED'}
}
$helper=Join-Path (Split-Path -LiteralPath $here) 'DF6-W07-Q03-FILE-WRITER-DIAGNOSTIC-R2\Exact-FileAuditObservation.ps1'
$helperBytes=[IO.File]::ReadAllBytes($helper)
$header=[Text.Encoding]::ASCII.GetBytes(('blob '+$helperBytes.Length+[char]0))
$sha1=[Security.Cryptography.SHA1]::Create()
try{$helperGit=[Convert]::ToHexString($sha1.ComputeHash([byte[]]($header+$helperBytes)))}finally{$sha1.Dispose()}
if($helperGit -ne 'C7CDC0097FBC80AA44EEAA1E4E82945DF5331B4A'){throw 'Pinned lookup helper mismatch'}
. ([scriptblock]::Create([Text.Encoding]::UTF8.GetString($helperBytes)))
# Win32 child uses GetTickCount64. On .NET 11 Environment.TickCount64
# instead excludes suspended time; never mix it with the native deadline.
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
function Assert-ScopedProjectQuiet {
 $flag='(?i)(DistillFlow|(^|[\\_. -])DF[-_ ]*(W07|Q02|Q03)|^W07(?:$|[-_. ])|^Q0[23](?:$|[-_. ]))'
 $sessionNames=@(& "$env:SystemRoot\System32\logman.exe" query -ets 2>&1)
 if($LASTEXITCODE -ne 0 -or @($sessionNames|Where-Object {$_ -match $flag}).Count){throw 'Project session preflight busy or unreadable'}
 $tasks=@(Get-ScheduledTask -ErrorAction Stop | Where-Object {
   $_.State -ne 'Disabled' -and (
      ($_.TaskPath+$_.TaskName) -match $flag -or
      @($_.Actions|Where-Object {
        $execProp=$_.PSObject.Properties['Execute']
        $argProp=$_.PSObject.Properties['Arguments']
        if($null -eq $execProp){return $false}
        $argText=if($null -ne $argProp){[string]$argProp.Value}else{''}
        (([string]$execProp.Value)+' '+$argText) -match $flag
      }).Count)
 })
 $services=@(Get-CimInstance -ClassName Win32_Service -ErrorAction Stop | Where-Object {
  ($_.State -eq 'Running' -or $_.StartMode -eq 'Auto') -and ($_.Name+' '+$_.PathName) -match $flag
 })
 $others=@(Get-CimInstance -ClassName Win32_Process -ErrorAction Stop | Where-Object {
  $_.ProcessId -ne $PID -and ($_.Name -match '^(writer-r3|q02[-_].*|q03[-_].*|w07[-_].*)\.exe$' -or
  ($_.ExecutablePath -and $_.ExecutablePath -match $flag))
 })
 if($tasks.Count -or $services.Count -or $others.Count){throw 'A project launcher or worker is still enabled or running'}
}
function Resolve-ObservedWriter([object]$Evidence) {
 if($Evidence.pid -notmatch '^0x[0-9a-fA-F]{1,8}$' -or
    $Evidence.sid -notmatch '^S-\d+(?:-\d+)+$' -or
    $Evidence.image -notmatch '^[A-Za-z]:\\') {return $null}
 $id64=[Convert]::ToUInt32($Evidence.pid.Substring(2),16)
 if($id64 -eq 0 -or $id64 -gt [int]::MaxValue){return $null}
 $targetProcess=$null
 try{
  $targetProcess=Get-Process -Id ([int]$id64) -ErrorAction Stop
  $imageNow=$targetProcess.MainModule.FileName
  $born=[DateTimeOffset]$targetProcess.StartTime.ToUniversalTime()
  $seen=[DateTimeOffset]$Evidence.utc
  if($targetProcess.HasExited -or !$imageNow -or
     $imageNow -ine $Evidence.image -or $born -gt $seen -or $seen -gt [DateTimeOffset]::UtcNow){return $null}
  return [pscustomobject]@{event_record_id=$Evidence.record_id;pid=$id64;subject_sid=$Evidence.sid;image=$imageNow;process_started_utc=$born.ToString('o');event_utc=$seen.ToString('o')}
 }catch{return $null}finally{if($targetProcess){$targetProcess.Dispose()}}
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
   [pscustomobject]@{sid=$kv['SubjectUserSid'];pid=$kv['ProcessId'];image=$kv['ProcessName'];utc=$record.TimeCreated.ToUniversalTime();record_id=$record.RecordId;xml=$record.ToXml()}
  }
 }
}
$lock=[Threading.Mutex]::new($false,'Global\DistillFlow-W07-FileAuditChange-R1')
$held=$false;$auditAttempt=$false;$auditOwned=$false;$saclAttempt=$false;$started=$false
$policyRestored=$true;$saclRestored=$true;$pos=0;$eventCount=$null;$writerEvidenceCount=$null;$runExit=$null;$status='PREFLIGHT_HOLD'
$liveLease=$null;$orig=$null;$daclBefore=$null;$p=$null;$out=$null;$stderr=$null;$imageHold=$null;$phase='preflight'
try{
 try{$held=$lock.WaitOne(0)}catch [Threading.AbandonedMutexException]{$held=$true;throw 'Audit mutex orphaned: no replay'}
 if(!$held -or (Read-Audit) -ne 'disabled' -or (Test-Path -LiteralPath $root)){throw 'Audit busy, nonbaseline, or nonce already attempted'}
 Assert-ScopedProjectQuiet
 # Retain local reservation through restoration. Diagnostic evidence does
 # not automatically settle the authoritative slot on success or failure.
 Invoke-W07BinaryPreflight $img.FullName $expected
 # The one shared dispatcher owns this already-persisted HELD lease.
 # Never acquire a second reservation or reopen the path from this child.
 Assert-SuccessorBrokerLease $SuccessorBrokerLease $SlotAnchor $SlotAnchorId $SlotBootBinding $ApprovedBatch
 $liveLease=$SuccessorBrokerLease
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
 [ordered]@{baseline='disabled';expected='success';image_sha256=$expected;diagnostic_scope='one sibling and one owned synthetic ETL'}|ConvertTo-Json -Compress|Set-Content -LiteralPath (Join-Path $root 'policy-pretransition.private.json') -Encoding UTF8
 $reauthAge=([DateTimeOffset]::UtcNow-$issue).TotalSeconds
 if($reauthAge -lt 0 -or $reauthAge -gt 180){throw 'Coordination receipt has expired before audit transition'}
 if((Read-Audit) -ne 'disabled'){throw 'Audit baseline changed immediately before transition'}
 $auditStart=[DistillFlow.W07.NativeClockR3]::GetTickCount64()
 $deadline=$auditStart+9000
 $auditAttempt=$true
 & $audit /set "/subcategory:$id" /success:enable | Out-Null
 if($LASTEXITCODE -ne 0 -or (Read-Audit) -ne 'success'){throw 'Success-only change ownership not confirmed'}
 $auditOwned=$true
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
  if($pos -eq 0 -and (([DistillFlow.W07.NativeClockR3]::GetTickCount64())-$auditStart) -lt 2500){Start-Sleep -Milliseconds 150}
 }while($pos -eq 0 -and (([DistillFlow.W07.NativeClockR3]::GetTickCount64())-$auditStart) -lt 2500)
 if($pos -lt 1 -or (([DistillFlow.W07.NativeClockR3]::GetTickCount64())-$auditStart) -ge 3000){throw 'Inherited sibling 4663 not validated in budget; no ETW start'}
 ConvertTo-Json -InputObject @($matching|ForEach-Object xml) -Compress | Set-Content -LiteralPath (Join-Path $root 'sibling-event.private.json') -Encoding UTF8
 $imageHold=[IO.File]::Open($img.FullName,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
 if((Get-FileHash -InputStream $imageHold -Algorithm SHA256).Hash -ne $expected -or (([DistillFlow.W07.NativeClockR3]::GetTickCount64())-$auditStart) -ge 3000){throw 'Prelaunch held-image hash or time budget failed'}
 $nativeOut=Join-Path $root 'native-stdout.private.txt'
 $nativeErr=Join-Path $root 'native-stderr.private.txt'
 $phase='start_attempt'
 $p=Start-Process -FilePath $img.FullName -WorkingDirectory $fixture -WindowStyle Hidden -PassThru -ArgumentList @('--explicit-synthetic-file-writer-r3',$ApprovedBatch,[string]$deadline) -RedirectStandardOutput $nativeOut -RedirectStandardError $nativeErr
 $started=$true
 $remaining=10000-[int](([DistillFlow.W07.NativeClockR3]::GetTickCount64())-$auditStart)
 if($remaining -le 0 -or !$p.WaitForExit($remaining)){throw 'Runtime outcome unknown; preserve original output; do not kill, retry, or stop by name'}
 $runExit=$p.ExitCode
 $out=Get-Content -LiteralPath $nativeOut -Raw
 $stderr=Get-Content -LiteralPath $nativeErr -Raw
 $status=if($runExit -eq 0){'CAPTURE_EXIT_ZERO_EVIDENCE_PENDING'}else{'CANDIDATE_HOLD_NO_RETRY'}
}catch{
 $status=if($phase -eq 'start_attempt'){'EXECUTION_HELD_NO_RETRY'}elseif($phase -eq 'short_audit'){'INHERITED_CONTROL_OR_ARM_HOLD'}else{'PREFLIGHT_HOLD'}
}finally{
 if($auditAttempt){
  $policyRestored=$false
  try{
   $seenAudit=Read-Audit
   if($auditOwned -and $seenAudit -eq 'success'){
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
 # Borrowed lease: only the outer dispatcher may dispose after output and cleanup.
 # This runner cannot mark the shared journal SETTLED.
 if($held){$lock.ReleaseMutex()}
 $lock.Dispose()
}
if($null -ne $out){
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
   $guidAlias=@($names|Where-Object {$_ -match '^\\\\\?\\Volume\{'})
   if($guidAlias.Count -ne 1){throw 'Bound volume alias unavailable'}
   $names=@(($names+@($etl,('\??\'+$etl),('\??\'+$guidAlias[0].Substring(4))))|Select-Object -Unique)
   $lo=[DateTimeOffset][DateTime]::FromFileTimeUtc([long]$beg[0].Groups[1].Value)
   $hi=[DateTimeOffset][DateTime]::FromFileTimeUtc([long]$end[0].Groups[1].Value)
   $lookupBudget=[Diagnostics.Stopwatch]::StartNew()
   do {
    $observed=@(Exact-Events $names $lo $hi)
    if(!$observed.Count -and $lookupBudget.ElapsedMilliseconds -lt 750){Start-Sleep -Milliseconds 150}
   }while(!$observed.Count -and $lookupBudget.ElapsedMilliseconds -lt 750)
   $eventCount=$observed.Count
   if($eventCount){ConvertTo-Json -InputObject @($observed|ForEach-Object xml) -Compress | Set-Content -LiteralPath (Join-Path $root 'etl-events.private.json') -Encoding UTF8}
   $writers=@($observed|ForEach-Object {Resolve-ObservedWriter $_})
   $writerEvidenceCount=$writers.Count
   if($writerEvidenceCount){
    ConvertTo-Json -InputObject $writers -Compress | Set-Content -LiteralPath (Join-Path $root 'observed-writer-process.private.json') -Encoding UTF8
   }
   $status=if($writerEvidenceCount){'OBSERVED_WRITE_ACTOR_CORROBORATED_NOT_EXCLUSIVE'}
       elseif($eventCount){'EXACT_WRITE_ACCESS_OBSERVED_ATTRIBUTION_UNVERIFIED'}
       else{'NO_RECORD_IN_FIXED_WINDOW'}
  }catch{$status='POSTCONDITION_EVIDENCE_HOLD'}
 }
}
if(!$policyRestored -or !$saclRestored){$status='RESTORATION_UNCONFIRMED_NO_RETRY'}
[ordered]@{status=$status;sibling_write_event_count=$pos;native_started=$started;native_exit=$runExit;etl_write_events=$eventCount;process_corroborated_write_events=$writerEvidenceCount;writer_attribution=$(if($writerEvidenceCount){'OBSERVED_ACTOR_ONLY'}else{'UNVERIFIED'});audit_restored=$policyRestored;sacl_restored=$saclRestored;qualification=$false}|ConvertTo-Json -Compress
