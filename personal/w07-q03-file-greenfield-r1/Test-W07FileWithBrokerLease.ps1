$ErrorActionPreference='Stop'
$id='11111111111111111111111111111111';$boot='22222222222222222222222222222222';$batch='33333333333333333333333333333333'
$base=Join-Path $env:USERPROFILE ('DF-W07-OuterFixture-'+[guid]::NewGuid().ToString('N'))
$d=Join-Path $base ('DF-W07-Isolated-Slot-Candidate-'+$id)
[void][IO.Directory]::CreateDirectory($d)
$slot=Join-Path $d 'w07-etw.slot'
$history=Join-Path $d 'original-slot.private.snapshot'
$ticket=Join-Path $d 'cutover.private.json'
$route=Join-Path $d 'shared-entry.parked.json'
[IO.File]::WriteAllText($slot,('DF-W07-LOCAL-SLOT-V1 '+$id+[char]10),[Text.Encoding]::ASCII)
[IO.File]::WriteAllText($history,'isolated synthetic retained history')
$h=(Get-FileHash -LiteralPath $history).Hash
[IO.File]::WriteAllText($ticket,(@{type='W07_SLOT_MIGRATION_CANDIDATE_ONLY';active=$false;capture_permitted=$false;held_attempt_preserved=$true;candidate_id=$id;old_journal_sha256=$h}|ConvertTo-Json -Compress))
[IO.File]::WriteAllText($route,(@{schema='W07_SUCCESSOR_SHARED_ENTRY_PARKED_V1';capture_permitted=$false;anchor=$id;history_sha256=$h;lanes=@{Q02='PARKED';Q03_FILE='PARKED';Q03_RT='PARKED'}}|ConvertTo-Json -Compress))
$p=@{Root=$d;Anchor=$id;Boot=$boot;Batch=$batch;History=$h;TicketDigest=(Get-FileHash -LiteralPath $ticket).Hash;RouteDigest=(Get-FileHash -LiteralPath $route).Hash;WindowDigest=('A'*64);ImageDigest=('B'*64)}
$before=(Get-FileHash -LiteralPath $slot).Hash
try{Invoke-W07FileWithBrokerLease @p -VerifyAndConsumeQualifiedGrant {'OBSERVATION_ONLY'} -InvokePinnedWriter {throw 'WRITER_MUST_NOT_RUN'};throw 'DENIAL_EXPECTED'}catch{if($_.Exception.Message -cne 'QUALIFIED_GRANT_NOT_CONSUMED'){throw}}
if((Get-FileHash -LiteralPath $slot).Hash -cne $before){throw 'DENIAL_MUTATED_JOURNAL'}
$result=Invoke-W07FileWithBrokerLease @p -VerifyAndConsumeQualifiedGrant {
 param($s)
 if($s.attempt -cne $batch -or $s.anchor -cne $id -or $s.coordination_window -cne ('A'*64)){throw 'BAD_SCOPE'}
 'ADMITTED_AND_CONSUMED_FOR_EXACT_SCOPE'
} -InvokePinnedWriter {
 param($lease)
 $s=Read-W07SlotJournal $lease.stream $id
 if($s.active.attempt -cne $batch -or $s.active.boot_binding -cne $boot){throw 'WRONG_HELD'}
 'ONE_BORROWED_WRITER_CALL'
}
if($result -cne 'ONE_BORROWED_WRITER_CALL'){throw 'BAD_CALL_COUNT'}
try{Invoke-W07FileWithBrokerLease @p -VerifyAndConsumeQualifiedGrant {throw 'DO_NOT_QUERY_AGAIN'} -InvokePinnedWriter {throw 'DO_NOT_INVOKE_AGAIN'};throw 'REFUSAL_EXPECTED'}catch{if($_.Exception.Message -cne 'SUCCESSOR_JOURNAL_NOT_PRISTINE'){throw}}
$lines=@(Get-Content -LiteralPath $slot)
if($lines.Count -ne 2 -or $lines[1] -cne ('HELD Q03_FILE '+$boot+' '+$batch)){throw 'UNEXPECTED_SETTLEMENT'}
[ordered]@{scoped_fixture_only=$true;unverified_grant_did_not_mutate=$true;single_borrowed_writer_call=$true;repeat_rejected=$true;held_preserved=$true;production_writer_invoked=$false;real_slot_touched=$false;etw_started=$false}|ConvertTo-Json -Compress
