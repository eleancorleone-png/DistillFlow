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
$fixtureSlot=$slot
$before=(Get-FileHash -LiteralPath $slot).Hash
$counts=@{ready=0;grant=0;writer=0;busy=0}
$ports=@{
 ConfirmCommissionedTerminal={
    $counts.ready++
    'COMMISSIONED_TERMINAL_AND_PROTECTED_READER_CURRENT'
 }
 ReadIndependentTerminal={throw 'fixture has no terminal'}
 VerifyProtectedSameRunTerminal={throw 'unexpected terminal verification'}
}
# The exclusive lock must exist before grant consumption, even though no
# HELD line is permitted until the authority has admitted the attempt.
$checkBusy={
 foreach($other in @('Q02','Q03_FILE','Q03_RT')){
    $contender=$null
    try{
        $contender=Enter-W07CaptureSlot -Anchor $fixtureSlot -ExpectedAnchorId $id -Lane $other -BootBinding $boot -Attempt ('4'*32)
        throw 'CONTENDER_OBTAINED_SLOT_DURING_ADMISSION'
    }catch{
        if($_.Exception.Message -cne 'SLOT_BUSY' -and
           !($IsLinux -and $_.Exception.GetBaseException() -is [IO.IOException] -and
           ($_.Exception.GetBaseException().HResult -band 0xffff) -eq 11)){throw}
        $counts.busy++
    }finally{if($null -ne $contender){Exit-W07CaptureSlot $contender}}
 }
}
$readerPins=@{Root=$d;ExpectedAnchor=$id;ExpectedHistory=$h;ExpectedTicketDigest=$p.TicketDigest;ExpectedRouteDigest=$p.RouteDigest}
foreach($l in @('Q02','Q03_FILE','Q03_RT')){
 $parked=Get-W07SuccessorParkedAdmission @readerPins -Lane $l
 if($parked.lane -cne $l -or $parked.state -cne 'PARKED' -or $parked.capture_permitted){throw 'PARKED_CONTRACT_CHANGED'}
}
try{
 Invoke-W07FileWithBrokerLease @p @ports -VerifyAndConsumeQualifiedGrant {
    & $checkBusy
    'OBSERVATION_ONLY'
 } -InvokePinnedWriter {throw 'WRITER_MUST_NOT_RUN'}
 throw 'DENIAL_EXPECTED'
}catch{if($_.Exception.Message -cne 'QUALIFIED_GRANT_NOT_CONSUMED'){throw}}
if((Get-FileHash -LiteralPath $slot).Hash -cne $before){throw 'DENIAL_MUTATED_JOURNAL'}
if($counts.busy -ne 3){throw 'MISSING_INTERLOCK_EVIDENCE'}
# Pre-existing contention and stale/malformed bindings must not reach an endpoint.
$held=Open-W07SlotAnchor $slot
try{
 try{
    Invoke-W07FileWithBrokerLease @p @ports -VerifyAndConsumeQualifiedGrant {throw 'UNEXPECTED_GRANT'} -InvokePinnedWriter {throw 'UNEXPECTED_WRITER'}
    throw 'DID_NOT_REFUSE_BUSY'
 }catch{
    if($_.Exception.Message -cne 'SLOT_BUSY' -and
       !($IsLinux -and $_.Exception.GetBaseException() -is [IO.IOException] -and
       ($_.Exception.GetBaseException().HResult -band 0xffff) -eq 11)){throw}
 }
}finally{$held.Dispose()}
foreach($invalid in @(@{Boot='A'*32},@{Batch=(('3'*32)+[char]10)},@{ImageDigest=(('B'*64)+[char]10)})){
 $bad=$p.Clone()
 foreach($k in $invalid.Keys){$bad[$k]=$invalid[$k]}
 try{
    Invoke-W07FileWithBrokerLease @bad @ports -VerifyAndConsumeQualifiedGrant {throw 'UNEXPECTED_GRANT'} -InvokePinnedWriter {throw 'UNEXPECTED_WRITER'}
    throw 'INVALID_BINDING_ACCEPTED'
 }catch{if($_.Exception.Message -cne 'INVALID_BINDING' -and $_.Exception -isnot [System.Management.Automation.ParameterBindingException]){throw}}
}
foreach($pin in @('RouteDigest','TicketDigest','History')){
 $invalidPin=$p.Clone();$invalidPin[$pin]='F'*64
 try{
    Invoke-W07FileWithBrokerLease @invalidPin @ports -VerifyAndConsumeQualifiedGrant {throw 'UNEXPECTED_GRANT'} -InvokePinnedWriter {throw 'UNEXPECTED_WRITER'}
    throw 'INVALID_PIN_ACCEPTED'
 }catch{
    $expectedError=@{RouteDigest='ROUTE_PIN_MISMATCH';TicketDigest='PINNED_MEMBER_DIGEST_MISMATCH';History='CANDIDATE_NOT_PINNED_PARKED'}
    if($_.Exception.Message -cne $expectedError[$pin]){throw}
 }
}
if($counts.ready -ne 1 -or (Get-FileHash -LiteralPath $slot).Hash -cne $before){throw 'PRECONDITION_REACHED_ENDPOINT_OR_MUTATED_JOURNAL'}
# Role replies are protocol values, not text for a linguistic comparison.
# A malformed readiness must not spend a grant. A malformed grant reply
# may already represent a consumed grant: do not reserve, write, or retry.
$badPorts=$ports.Clone()
$badPorts.ConfirmCommissionedTerminal={ 'COMMISSIONED_TERMINAL_AND_PROTECTED_READER_CURRENT'+[char]0 }
try{
 Invoke-W07FileWithBrokerLease @p @badPorts -VerifyAndConsumeQualifiedGrant {throw 'UNEXPECTED_GRANT'} -InvokePinnedWriter {throw 'UNEXPECTED_WRITER'}
 throw 'MALFORMED_READINESS_ACCEPTED'
}catch{if($_.Exception.Message -cne 'TERMINAL_ENDPOINT_NOT_READY'){throw}}
$badPorts.ConfirmCommissionedTerminal={ 'COMMISSIONED_TERMINAL_AND_PROTECTED_READER_CURRENT' }
try{
 Invoke-W07FileWithBrokerLease @p @badPorts -VerifyAndConsumeQualifiedGrant {'ADMITTED_AND_CONSUMED_FOR_EXACT_SCOPE'+[char]0} -InvokePinnedWriter {throw 'UNEXPECTED_WRITER'}
 throw 'MALFORMED_GRANT_ACCEPTED'
}catch{if($_.Exception.Message -cne 'QUALIFIED_GRANT_NOT_CONSUMED'){throw}}
if((Get-FileHash -LiteralPath $slot).Hash -cne $before){throw 'MALFORMED_REPLY_MUTATED_JOURNAL'}
# A synthetic grant is test data only; stop at a missing terminal.
$ports.ReadIndependentTerminal={}
try{
 Invoke-W07FileWithBrokerLease @p @ports -VerifyAndConsumeQualifiedGrant {
    param($s)
    if($s.attempt -cne $batch -or $s.anchor -cne $id -or $s.coordination_window -cne ('A'*64)){throw 'BAD_SCOPE'}
    & $checkBusy
    $counts.grant++
    'ADMITTED_AND_CONSUMED_FOR_EXACT_SCOPE'
 } -InvokePinnedWriter {
    param($lease)
    $s=Read-W07SlotJournal $lease.stream $id
    if($s.active.attempt -cne $batch -or $s.active.boot_binding -cne $boot -or $s.active.lane -cne 'Q03_FILE'){throw 'WRONG_HELD'}
    $counts.writer++
    '{"status":"CAPTURE_EXIT_ZERO_EVIDENCE_PENDING","sibling_write_event_count":1,"native_started":true,"native_exit":0,"etl_write_events":null,"process_corroborated_write_events":null,"writer_attribution":"UNVERIFIED","audit_restored":true,"sacl_restored":true,"qualification":false}'
 }
 throw 'MISSING_TERMINAL_ACCEPTED'
}catch{if($_.Exception.Message -cne 'INDEPENDENT_TERMINAL_UNAVAILABLE'){throw}}
try{Invoke-W07FileWithBrokerLease @p @ports -VerifyAndConsumeQualifiedGrant {throw 'DO_NOT_QUERY_AGAIN'} -InvokePinnedWriter {throw 'DO_NOT_INVOKE_AGAIN'};throw 'REFUSAL_EXPECTED'}catch{if($_.Exception.Message -cne 'SUCCESSOR_JOURNAL_NOT_PRISTINE'){throw}}
$lines=@(Get-Content -LiteralPath $slot)
if($lines.Count -ne 2 -or $lines[1] -cne ('HELD Q03_FILE '+$boot+' '+$batch)){throw 'UNEXPECTED_SETTLEMENT'}
if($counts.ready -ne 2 -or $counts.grant -ne 1 -or $counts.writer -ne 1 -or $counts.busy -ne 6){throw 'UNEXPECTED_ENDPOINT_COUNT'}
[ordered]@{scoped_fixture_only=$true;unverified_grant_did_not_mutate=$true;single_borrowed_writer_call=$true;repeat_rejected=$true;held_preserved=$true;parked_reads=3;noncanonical_role_replies_refused=2;blocked_contenders=$counts.busy;busy_before_endpoint=$true;invalid_bindings_refused=3;wrong_pins_refused=3;production_writer_invoked=$false;real_slot_touched=$false;etw_started=$false}|ConvertTo-Json -Compress
