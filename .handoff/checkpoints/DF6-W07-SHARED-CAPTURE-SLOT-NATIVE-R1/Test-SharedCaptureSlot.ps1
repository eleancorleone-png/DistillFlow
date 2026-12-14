$ErrorActionPreference='Stop'
$root=Join-Path $env:USERPROFILE ('DF-W07-Slot-R1-Test-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $root
foreach($f in @('Shared-CaptureSlot.ps1','worker.ps1')){
 Copy-Item -LiteralPath (Join-Path $PSScriptRoot $f) -Destination (Join-Path $root $f)
}
$ErrorActionPreference='Stop'
. (Join-Path $root 'Shared-CaptureSlot.ps1')
$anchor=Join-Path $root 'w07-etw.slot'
$anchorId='11111111111111111111111111111111'
$boot='22222222222222222222222222222222'
$format='DF-W07-LOCAL-SLOT-V1 '+$anchorId+[char]10
[IO.File]::WriteAllText($anchor,$format)
$jobs=@()
$map=@{Q02='33333333333333333333333333333333';Q03_FILE='44444444444444444444444444444444';Q03_RT='55555555555555555555555555555555'}
$exe=(Get-Process -Id $PID).Path
foreach($lane in $map.Keys){
 $args=@('-NoProfile','-File',('"'+(Join-Path $root 'worker.ps1')+'"'),'-Lane',$lane,'-Attempt',$map[$lane],'-Root',('"'+$root+'"'))
 $jobs+=Start-Process -FilePath $exe -ArgumentList $args -WindowStyle Hidden -PassThru
}
$watch=[Diagnostics.Stopwatch]::StartNew()
do{
 $ready=@($map.Keys|Where-Object {Test-Path -LiteralPath (Join-Path $root ('ready-'+$_))}).Count
 if($ready -lt 3){Start-Sleep -Milliseconds 50}
}while($ready -lt 3 -and $watch.ElapsedMilliseconds -lt 8000)
if($ready -ne 3){throw 'Workers did not reach barrier'}
[IO.File]::WriteAllText((Join-Path $root 'start.flag'),'start')
foreach($p in $jobs){if(!$p.WaitForExit(8000) -or $p.ExitCode -ne 0){throw 'Worker outcome unavailable'}}
$out=@($map.Keys|ForEach-Object {Get-Content -LiteralPath (Join-Path $root ('result-'+$_)) -Raw})
$reserved=@($out|Where-Object {$_ -eq 'RESERVED'}).Count
$rejected=@($out|Where-Object {$_ -in @('SLOT_BUSY','PREVIOUS_ATTEMPT_UNRESOLVED')}).Count
if($reserved -ne 1 -or $rejected -ne 2){throw ('Collision result '+($out -join ','))}
$sticky=$false
try{$l=Enter-W07CaptureSlot $anchor $anchorId 'Q03_RT' ('9'*32) ('a'*32);Exit-W07CaptureSlot $l}catch{
 if($_.Exception.Message -ne 'PREVIOUS_ATTEMPT_UNRESOLVED'){throw};$sticky=$true
}
if(!$sticky){throw 'Unsettled slot was incorrectly acquired'}
$d2=Join-Path $root 'synthetic-settlement';$null=New-Item -ItemType Directory -Path $d2
$a2=Join-Path $d2 'w07-etw.slot'
[IO.File]::WriteAllText($a2,$format)
$a='66666666666666666666666666666666'
$l=Enter-W07CaptureSlot $a2 $anchorId 'Q03_FILE' $boot $a
$wrong=$false
try{Complete-W07CaptureSlot $l {param($lease,$evidence) $lease.attempt -ceq $evidence.attempt} @{attempt=('0'*32)}}catch{
 if($_.Exception.Message -ne 'TERMINAL_UNVERIFIED'){throw};$wrong=$true
}
if(!$wrong){throw 'Wrong terminal token accepted'}
Complete-W07CaptureSlot $l {param($lease,$evidence) $lease.attempt -ceq $evidence.attempt} @{attempt=$a}
Exit-W07CaptureSlot $l
$replay=$false
try{$l=Enter-W07CaptureSlot $a2 $anchorId 'Q02' $boot $a;Exit-W07CaptureSlot $l}catch{
 if($_.Exception.Message -ne 'ATTEMPT_REPLAY'){throw};$replay=$true
}
if(!$replay){throw 'Attempt replay accepted'}
$l=Enter-W07CaptureSlot $a2 $anchorId 'Q02' $boot ('7'*32)
Complete-W07CaptureSlot $l {param($lease,$evidence) $lease.attempt -ceq $evidence.attempt} @{attempt=('7'*32)}
Exit-W07CaptureSlot $l
[IO.File]::AppendAllText($a2,'HELD Q02 ')
$torn=$false
try{$l=Enter-W07CaptureSlot $a2 $anchorId 'Q02' $boot ('8'*32);Exit-W07CaptureSlot $l}catch{
 if($_.Exception.Message -ne 'JOURNAL_TORN'){throw};$torn=$true
}
if(!$torn){throw 'Torn journal accepted'}
[ordered]@{independent_windows_processes=3;simultaneous_winners=$reserved;simultaneous_denied=$rejected;prior_attempt_blocks_new_boot=$sticky;wrong_terminal_denied=$wrong;settle_then_other_lane=$true;replay_denied=$replay;torn_journal_denied=$torn;etw_api_calls=0;policy_changes=0;production_anchor_provisioned=$false}|ConvertTo-Json -Compress