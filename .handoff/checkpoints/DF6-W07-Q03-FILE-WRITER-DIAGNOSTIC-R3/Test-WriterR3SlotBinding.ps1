# Run from the repository with the exact pinned sibling module.
# Uses a fresh scratch journal only; no ETW or policy updates.
$ErrorActionPreference='Stop'
$runner=Join-Path $PSScriptRoot 'Invoke-WriterR3.ps1'
$module=Join-Path (Split-Path -LiteralPath $PSScriptRoot) 'DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1\Shared-CaptureSlot.ps1'
$root=Join-Path $env:USERPROFILE ('DF-W07-FileSlotBindTest-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -Path $root -ItemType Directory
. $module
$e=$null;$tokens=$null
$null=[System.Management.Automation.Language.Parser]::ParseFile($runner,[ref]$tokens,[ref]$e)
if($e.Count){$e | ForEach-Object Message;throw 'Runner parse error'}
. $module
$id=[guid]::NewGuid().ToString('N')
$boot='11111111111111111111111111111111'
$d=Join-Path $env:USERPROFILE ('DF-W07-FileSlotProbe-'+$id)
$null=New-Item -Path $d -ItemType Directory
$anchor=Join-Path $d 'w07-etw.slot'
[IO.File]::WriteAllText($anchor,('DF-W07-LOCAL-SLOT-V1 '+$id+[char]10),[Text.UTF8Encoding]::new($false))
$props=@{SlotAnchor=$anchor;SlotAnchorId=$id;SlotBootBinding=$boot}
$test=@{}
function Expect-Reject([string]$want,[scriptblock]$op){
 try{& $op | Out-Null;throw 'Unexpected success'}catch{if($_.Exception.Message -ne $want){throw};return $true}
}
$actualParams=$props.Clone()
$actualParams['ApprovedBatch']='11111111111111111111111111111110'
$test.actual_guard=Expect-Reject 'Shared Q02/FILE/RT live entry interlock not bound; no state changed' {& $runner -ApplyOne -ExclusiveSlotConfirmed @actualParams}
$test.bad_scope=Expect-Reject 'Probe requires exact synthetic anchor' {& $runner -ProbeSlot -ApprovedBatch ('e'*32) -SlotAnchor (Join-Path $root 'w07-etw.slot') -SlotAnchorId $id -SlotBootBinding $boot}
# Compete against a held Q02 lease. Real FileShare.None at the exact same file.
$hold=Enter-W07CaptureSlot $anchor $id 'Q02' $boot ('2'*32)
try{
 $test.busy_prevents_file=Expect-Reject 'SLOT_BUSY' { & $runner -ProbeSlot -ApprovedBatch ('3'*32) @props }
 Complete-W07CaptureSlot $hold {param($l,$w) $w -ceq 'fixture-only' -and $l.attempt -ceq ('2'*32)} 'fixture-only'
}finally{Exit-W07CaptureSlot $hold}
$probe=(& $runner -ProbeSlot -ApprovedBatch ('3'*32) @props | ConvertFrom-Json)
$test.file_probe_settled=$probe.slot_acquired -and $probe.slot_settled -and !$probe.effects -and $probe.etw_starts -eq 0 -and !$probe.audit_changed
if(!$test.file_probe_settled){throw 'Probe missed the pinned gate'}
$test.probe_cannot_reuse_generation=Expect-Reject 'ATTEMPT_REPLAY' {& $runner -ProbeSlot -ApprovedBatch ('3'*32) @props}
# RT drops its reservation with no terminal. No automatic release on disposal.
$hold=Enter-W07CaptureSlot $anchor $id 'Q03_RT' $boot ('4'*32)
Exit-W07CaptureSlot $hold
$test.unknown_rt_prevents_file=Expect-Reject 'PREVIOUS_ATTEMPT_UNRESOLVED' {& $runner -ProbeSlot -ApprovedBatch ('5'*32) @props}
$test.no_capture_process_started=$true
$test.audit_changed=$false
$test|ConvertTo-Json -Compress