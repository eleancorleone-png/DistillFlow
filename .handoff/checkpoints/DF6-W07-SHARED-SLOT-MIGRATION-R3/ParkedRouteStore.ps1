Set-StrictMode -Version Latest
# Isolated route-store prototype. Never returns a capture permit.
function Read-ParkedRecord([string]$Path){
 $i=Get-Item -LiteralPath $Path -Force
 if($i.PSIsContainer -or $i.Length -gt 8192 -or ($i.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'INVALID_RECORD_FILE'}
 $b=[IO.File]::ReadAllBytes($Path)
 $s=[Text.UTF8Encoding]::new($false,$true).GetString($b)|ConvertFrom-Json -AsHashtable
 if($s.schema -cne 'W07_TRIAL_PARKED_ROUTE_R3' -or $s.state -cne 'PARKED_ALL' -or $s.capture_permitted -isnot [bool] -or $s.capture_permitted -or
    $s.epoch -isnot [long] -or $s.epoch -lt 1 -or $s.epoch -gt 2147483646 -or $s.anchor -cnotmatch '^[a-f0-9]{32}$' -or
    $s.old_history_sha256 -cnotmatch '^[a-fA-F0-9]{64}$' -or $s.lanes.Count -ne 3){throw 'INVALID_PARKED_RECORD'}
 foreach($name in @('Q02','Q03_FILE','Q03_RT')){if(!$s.lanes.ContainsKey($name) -or $s.lanes[$name] -cne 'PARKED'){throw 'INVALID_LANE_SET'}}
 return [pscustomobject]@{record=$s;digest=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($b))}
}
function Assert-TrialRoot([string]$Root){
 $i=Get-Item -LiteralPath $Root -Force
 if(!$i.PSIsContainer -or $i.FullName -cne $Root -or $i.Name -cnotmatch '^DF-W07-ParkedBrokerTrial-[a-f0-9]{32}$'){throw 'TRIAL_ROOT_REQUIRED'}
 for($d=$i;$d;$d=$d.Parent){if($d.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'REDIRECT_REJECTED'}}
}
function Get-ParkedRouteDecision([string]$Root,[string]$Lane,[long]$ExpectedEpoch){
 Assert-TrialRoot $Root
 $p=Read-ParkedRecord (Join-Path $Root 'route.json')
 if(!$p.record.lanes.ContainsKey($Lane)){throw 'UNBOUND_LANE'}
 if($p.record.epoch -ne $ExpectedEpoch){throw 'STALE_EPOCH'}
 return [pscustomobject]@{epoch=$p.record.epoch;lane=$Lane;capture_permitted=$false;status='PARKED'}
}
function Update-ParkedRoute([string]$Root,[string]$ExpectedDigest,[long]$ExpectedEpoch,[string]$DigestOfPriorHistory,[string]$NewAnchor,[switch]$AbortBeforeReplace){
 Assert-TrialRoot $Root
 if($ExpectedDigest -cnotmatch '^[a-fA-F0-9]{64}$' -or $DigestOfPriorHistory -cnotmatch '^[a-fA-F0-9]{64}$' -or $NewAnchor -cnotmatch '^[a-f0-9]{32}$'){throw 'INVALID_PRECONDITIONS'}
 $route=Join-Path $Root 'route.json'
 $lock=[IO.File]::Open((Join-Path $Root 'serialize.lock'),[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
 try{
  $cur=Read-ParkedRecord $route
  if($cur.digest -ine $ExpectedDigest -or $cur.record.epoch -ne $ExpectedEpoch){throw 'CAS_MISMATCH'}
  if($cur.record.old_history_sha256 -ine $DigestOfPriorHistory -or $cur.record.anchor -ceq $NewAnchor){throw 'HISTORY_OR_ANCHOR_MISMATCH'}
  $next=[ordered]@{schema='W07_TRIAL_PARKED_ROUTE_R3';state='PARKED_ALL';capture_permitted=$false;epoch=$ExpectedEpoch+1;anchor=$NewAnchor;old_history_sha256=$DigestOfPriorHistory;lanes=[ordered]@{Q02='PARKED';Q03_FILE='PARKED';Q03_RT='PARKED'}}
  $temp=Join-Path $Root ('staged-'+[guid]::NewGuid().ToString('N')+'.json')
  $bytes=[Text.UTF8Encoding]::new($false).GetBytes(($next|ConvertTo-Json -Compress))
  $f=[IO.File]::Open($temp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
  try{$f.Write($bytes,0,$bytes.Length);$f.Flush($true)}finally{$f.Dispose()}
  $pending=Read-ParkedRecord $temp
  if($pending.digest -ine [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))){throw 'STAGING_READBACK_FAILED'}
  if($AbortBeforeReplace){throw 'SIMULATED_INTERRUPT_BEFORE_REPLACE'}
  $backup=Join-Path $Root ('previous-'+$ExpectedEpoch+'-'+[guid]::NewGuid().ToString('N')+'.json')
  [IO.File]::Replace($temp,$route,$backup,$false)
  $after=Read-ParkedRecord $route
  $saved=Read-ParkedRecord $backup
  if($after.digest -ine $pending.digest -or $saved.digest -ine $cur.digest){throw 'COMMIT_UNCERTAIN_PARKED_NO_RETRY'}
  return [pscustomobject]@{epoch=$after.record.epoch;capture_permitted=$false;backup_verified=$true}
 }finally{$lock.Dispose()}
}
