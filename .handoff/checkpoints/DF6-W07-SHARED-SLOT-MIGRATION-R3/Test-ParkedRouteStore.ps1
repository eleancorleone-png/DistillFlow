. (Join-Path $PSScriptRoot 'ParkedRouteStore.ps1')
$ErrorActionPreference='Stop'
$root=Join-Path $env:USERPROFILE ('DF-W07-ParkedBrokerTrial-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $root
$r=Join-Path $root 'route.json'
[IO.File]::WriteAllBytes((Join-Path $root 'serialize.lock'),[byte[]]@())
$history='3'*64;$older='1'*32;$newer='2'*32
$shape=[ordered]@{schema='W07_TRIAL_PARKED_ROUTE_R3';state='PARKED_ALL';capture_permitted=$false;epoch=1;anchor=$older;old_history_sha256=$history;lanes=[ordered]@{Q02='PARKED';Q03_FILE='PARKED';Q03_RT='PARKED'}}
[IO.File]::WriteAllText($r,($shape|ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
$before=Read-ParkedRecord $r
function Reject([scriptblock]$fn,[string]$want){
 try{& $fn | Out-Null;throw 'EXPECTED_REJECTION'}catch{if($_.Exception.Message -ne $want){throw}}
 return $true
}
$interrupted=Reject {Update-ParkedRoute $root $before.digest 1 $history $newer -AbortBeforeReplace} 'SIMULATED_INTERRUPT_BEFORE_REPLACE'
$unchanged=(Read-ParkedRecord $r).digest -ceq $before.digest
$badHistory=Reject {Update-ParkedRoute $root $before.digest 1 ('4'*64) $newer} 'HISTORY_OR_ANCHOR_MISMATCH'
$locked=[IO.File]::Open((Join-Path $root 'serialize.lock'),[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
$lockRejected=$false
try{try{Update-ParkedRoute $root $before.digest 1 $history $newer|Out-Null}catch [IO.IOException]{$lockRejected=$true}}finally{$locked.Dispose()}
if(!$lockRejected -or !$unchanged){throw 'Concurrent or interrupted transition leaked into state'}
$change=Update-ParkedRoute $root $before.digest 1 $history $newer
$c=@('Q02','Q03_FILE','Q03_RT'|ForEach-Object {Get-ParkedRouteDecision $root $_ 2})
if($c.Count -ne 3 -or @($c|Where-Object {$_.capture_permitted -or $_.epoch -ne 2}).Count){throw 'Mixed epoch or capture permission'}
$stale=Reject {Get-ParkedRouteDecision $root 'Q03_FILE' 1} 'STALE_EPOCH'
$replay=Reject {Update-ParkedRoute $root $before.digest 1 $history $newer} 'CAS_MISMATCH'
$bad=Join-Path $root 'invalid.fixture.json'
$shape.lanes.Remove('Q03_RT')
[IO.File]::WriteAllText($bad,($shape|ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
$partial=Reject {Read-ParkedRecord $bad} 'INVALID_PARKED_RECORD'
[ordered]@{candidate_scope='PARKED_ONLY';three_lanes_same_epoch=$true;no_capture_permission=$true;stale_epoch_rejected=$stale;partial_route_rejected=$partial;interruption_kept_prior_state=$interrupted;concurrent_update_denied=$lockRejected;foreign_old_history_rejected=$badHistory;stale_compare_and_swap_rejected=$replay;prior_route_backup_exact=$change.backup_verified;production_routes_modified=$false;actual_etw=$false}|ConvertTo-Json -Compress
