param([switch]$ApplyOne,[string]$ApprovedBatch)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
if(!$ApplyOne){
 [pscustomobject]@{mode='PLAN_ONLY';capture=$false;effects=$false;positive_control='one known writer, one new synthetic .bin file'} | ConvertTo-Json -Compress
 return
}
if($ApprovedBatch -notmatch '^[0-9a-f]{32}$'){throw 'Fresh individually approved batch token required'}
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
if(!([Security.Principal.WindowsPrincipal]::new($identity)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Scoped audit preparation requires an admitted elevated diagnostic token'}
$base=$env:USERPROFILE
if($base -notmatch '^[A-Za-z]:\\Users\\[a-zA-Z0-9_. -]+$' -or ((Get-Item -LiteralPath $base -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Local nonredirected test workspace required'}
$dir=Join-Path $base ('DF-Q03-WriterPositive-'+$ApprovedBatch)
$file=Join-Path $dir 'known-writer-control.bin'
$id='{0CCE921D-69AE-11D9-BED3-505054503030}'
$audit=Join-Path $env:SystemRoot 'System32\auditpol.exe'
function Read-FileAudit {
 $rows=@((& $audit /get "/subcategory:$id" /r 2>&1)|Where-Object {$_ -match '0CCE921D-69AE-11D9-BED3-505054503030'})
 if($LASTEXITCODE -ne 0 -or $rows.Count -ne 1){throw 'Audit state unreadable'}
 $m=[regex]::Match([string]$rows[0],'\{?0CCE921D-69AE-11D9-BED3-505054503030\}?"?,(?<s>.*)$','IgnoreCase')
 if(!$m.Success){throw 'Audit format unverified'}
 $s=$m.Groups['s'].Value
 if($s -match '无审核|不审核|No Auditing'){return 'disabled'}
 $a=$s -match '成功|Success';$b=$s -match '失败|Failure'
 if($a -and $b){return 'both'}
 if($a){return 'success'}
 if($b){return 'failure'}
 throw 'Audit state unrecognized'
}
if((Read-FileAudit) -ne 'disabled' -or (Test-Path -LiteralPath $dir)){throw 'Expected baseline or fresh one-shot directory unavailable'}
$lock=[Threading.Mutex]::new($false,'Global\DistillFlow-W07-FileAuditChange-R1')
$held=$false;$auditAttempt=$false;$saclAttempt=$false;$wrote=$false;$restored=$false;$saclRestored=$false
$writtenAt=$null;$finishedAt=$null;$rule=$null;$orig=$null;$daclBefore=$null;$err='';$rawMatch=0;$exactObserved=0
$daclSections=[Security.AccessControl.AccessControlSections]'Owner,Group,Access'
try{
 try{$held=$lock.WaitOne(0)}catch [Threading.AbandonedMutexException]{$held=$true;throw 'Prior audit change outcome unknown'}
 if(!$held){throw 'Audit coordination busy'}
 New-Item -Path $dir -ItemType Directory | Out-Null
 if((Get-Item -Force -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Unexpected directory'}
 $create=[IO.File]::Open($file,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 $create.Dispose()
 $orig=Get-Acl -LiteralPath $file -Audit
 $daclBefore=$orig.GetSecurityDescriptorSddlForm($daclSections)
 $rule=[Security.AccessControl.FileSystemAuditRule]::new($identity.User,[Security.AccessControl.FileSystemRights]'WriteData,AppendData',[Security.AccessControl.InheritanceFlags]::None,[Security.AccessControl.PropagationFlags]::None,[Security.AccessControl.AuditFlags]::Success)
 $change=Get-Acl -LiteralPath $file -Audit
 $change.AddAuditRule($rule)
 $saclAttempt=$true
 Set-Acl -LiteralPath $file -AclObject $change
 $v=Get-Acl -LiteralPath $file -Audit
 $writtenMask=[Security.AccessControl.FileSystemRights]'WriteData,AppendData'
 $entries=@($v.GetAuditRules($true,$false,[Security.Principal.SecurityIdentifier])|Where-Object {
  $_.IdentityReference.Value -eq $identity.User.Value -and $_.AuditFlags -eq [Security.AccessControl.AuditFlags]::Success -and ($_.FileSystemRights -band $writtenMask) -eq $writtenMask
 })
 if($entries.Count -ne 1 -or $v.GetSecurityDescriptorSddlForm($daclSections) -ne $daclBefore -or (Read-FileAudit) -ne 'disabled'){
  throw 'Filesystem access DACL or audit baseline invalid'
 }
 [ordered]@{known_pid=$PID;known_sid=$identity.User.Value;known_image=[Diagnostics.Process]::GetCurrentProcess().MainModule.FileName;scope='one synthetic .bin file';old_audit='disabled'}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $dir 'known-writer.private.json') -Encoding UTF8
 $auditAttempt=$true
 & $audit /set "/subcategory:$id" /success:enable | Out-Null
 if($LASTEXITCODE -ne 0 -or (Read-FileAudit) -ne 'success'){throw 'Success-only audit could not be confirmed'}
 $writtenAt=[DateTime]::UtcNow
 $h=[IO.File]::Open($file,[IO.FileMode]::Open,[IO.FileAccess]::Write,[IO.FileShare]::Read)
 try{
  $bytes=[Text.Encoding]::ASCII.GetBytes('W07 known-writer audit control only')
  $h.Write($bytes,0,$bytes.Length)
  $h.Flush($true)
 }finally{$h.Dispose()}
 $finishedAt=[DateTime]::UtcNow
 $wrote=$true
} catch {$err=$_.FullyQualifiedErrorId}
finally {
 if($auditAttempt){
  try{
   if((Read-FileAudit) -in @('success','both')){
    & $audit /set "/subcategory:$id" /success:disable | Out-Null
    if($LASTEXITCODE -ne 0){throw 'restore command failed'}
   }
   $restored=(Read-FileAudit) -eq 'disabled'
  }catch{$restored=$false}
 }else{$restored=$true}
 if($saclAttempt){
  try{
   $v=Get-Acl -LiteralPath $file -Audit
   $v.RemoveAuditRuleSpecific($rule)
   Set-Acl -LiteralPath $file -AclObject $v
   $after=Get-Acl -LiteralPath $file -Audit
   $section=[Security.AccessControl.AccessControlSections]::Audit
   $saclRestored=$after.GetSecurityDescriptorSddlForm($daclSections) -eq $daclBefore -and $after.GetSecurityDescriptorSddlForm($section) -eq $orig.GetSecurityDescriptorSddlForm($section)
  }catch{$saclRestored=$false}
 }else{$saclRestored=$true}
 if($held){$lock.ReleaseMutex()}
 $lock.Dispose()
}
$fetch='not_run'
if($wrote -and $restored){
 $lo=$writtenAt.AddMilliseconds(-10).ToString("yyyy-MM-dd'T'HH:mm:ss.fffffff'Z'")
 $hi=$finishedAt.AddSeconds(1).ToString("yyyy-MM-dd'T'HH:mm:ss.fffffff'Z'")
 $query="*[System[Provider[@Name='Microsoft-Windows-Security-Auditing'] and EventID=4663 and TimeCreated[@SystemTime >= '$lo' and @SystemTime <= '$hi']]][EventData[Data[@Name='ObjectName']='$file']]"
 try{
   $events=@(Get-WinEvent -LogName Security -FilterXPath $query -MaxEvents 33 -ErrorAction Stop)
   $rawMatch=$events.Count
   $fetch=if($rawMatch -ge 33){'bound_exceeded'}else{'exact_path_events_read'}
   if($rawMatch -lt 33){
    $xml=@($events | ForEach-Object {$_.ToXml()})
    foreach($x in $xml){
      [xml]$e=$x;$kv=@{}
      foreach($p in @($e.Event.EventData.Data)){$kv[[string]$p.Name]=[string]$p.'#text'}
      if($kv.ObjectName -cne $file -or $kv.ObjectType -ne 'File' -or $kv.SubjectUserSid -ne $identity.User.Value -or
         $kv.AccessMask -notmatch '^0x[0-9a-fA-F]{1,8}$' -or $kv.ProcessId -notmatch '^0x[0-9a-fA-F]{1,8}$'){continue}
      if([Convert]::ToUInt32($kv.ProcessId.Substring(2),16) -eq $PID -and ([Convert]::ToUInt32($kv.AccessMask.Substring(2),16) -band 6)){++$exactObserved}
    }
    ConvertTo-Json -InputObject $xml -Compress|Set-Content -LiteralPath (Join-Path $dir 'exact-control-4663.private.json') -Encoding UTF8
   }
 }catch{if($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*'){$fetch='no_exact_match'}else{$fetch='query_error'}}
}
[ordered]@{one_synthetic_write_finished=$wrote;exact_path_events=$rawMatch;known_writer_events=$exactObserved;lookup_state=$fetch;audit_restored=$restored;sacl_restored=$saclRestored;operation_error=$err;etw=$false;qualification=$false}|ConvertTo-Json -Compress
