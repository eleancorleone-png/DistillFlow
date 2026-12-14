param([string]$Lane,[string]$Attempt,[string]$Root)
$ErrorActionPreference='Stop'
. (Join-Path $Root 'Shared-CaptureSlot.ps1')
$anchor=Join-Path $Root 'w07-etw.slot'
[IO.File]::WriteAllText((Join-Path $Root ('ready-'+$Lane)),'1')
$watch=[Diagnostics.Stopwatch]::StartNew()
while(!(Test-Path -LiteralPath (Join-Path $Root 'start.flag'))){
 if($watch.ElapsedMilliseconds -gt 10000){throw 'Test barrier timed out'}
 Start-Sleep -Milliseconds 30
}
try{
 $lease=Enter-W07CaptureSlot $anchor '11111111111111111111111111111111' $Lane '22222222222222222222222222222222' $Attempt
 [IO.File]::WriteAllText((Join-Path $Root ('result-'+$Lane)),'RESERVED')
 # Exit without terminal or explicit cleanup, simulating holder loss after durable reserve.
 exit 0
}catch{
 [IO.File]::WriteAllText((Join-Path $Root ('result-'+$Lane)),$_.Exception.Message)
 exit 0
}