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

$ready={ 'COMMISSIONED_TERMINAL_AND_PROTECTED_READER_CURRENT' }
$before=(Get-FileHash -LiteralPath $slot).Hash
try{Invoke-W07FileWithBrokerLease @p -ConfirmCommissionedTerminal {'NOT_BOUND'} -VerifyAndConsumeQualifiedGrant {throw 'must not consume'} -InvokePinnedWriter {throw 'must not run'} -ReadIndependentTerminal {} -VerifyProtectedSameRunTerminal {};throw 'unready endpoint was not refused'}catch{if($_.Exception.Message -cne 'TERMINAL_ENDPOINT_NOT_READY'){throw}}
if((Get-FileHash -LiteralPath $slot).Hash -cne $before){throw 'unready endpoint changed slot'}
$fakeGrant={ 'ADMITTED_AND_CONSUMED_FOR_EXACT_SCOPE' }
# Synthetic wire examples only. No writer or ETW API is called.
$pendingR3='{"status":"CAPTURE_EXIT_ZERO_EVIDENCE_PENDING","sibling_write_event_count":1,"native_started":true,"native_exit":0,"etl_write_events":null,"process_corroborated_write_events":null,"writer_attribution":"UNVERIFIED","audit_restored":true,"sacl_restored":true,"qualification":false}'
$noEffectWriter={ param($lease) $pendingR3 }
$verifier={param($lease,$terminal) $lease.attempt -ceq $terminal.attempt}
try{Invoke-W07FileWithBrokerLease @p -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter $noEffectWriter -ReadIndependentTerminal {} -VerifyProtectedSameRunTerminal {throw 'must not verify absent proof'};throw 'missing rejection'}catch{if($_.Exception.Message -cne 'INDEPENDENT_TERMINAL_UNAVAILABLE'){throw}}
if(@(Get-Content -LiteralPath $slot).Count -ne 2){throw 'missing terminal changed HELD'}
# Each case gets a fresh isolated artifact; never reset a real or live journal.
function New-IsolatedCase {
 $newRoot=Join-Path $env:USERPROFILE ('DF-W07-TerminalFixture-'+[guid]::NewGuid().ToString('N'))
 [void][IO.Directory]::CreateDirectory($newRoot)
 $dst=Join-Path $newRoot ('DF-W07-Isolated-Slot-Candidate-'+$id)
 [void][IO.Directory]::CreateDirectory($dst)
 foreach($file in @($history,$ticket,$route)){Copy-Item -LiteralPath $file -Destination $dst}
 [IO.File]::WriteAllText((Join-Path $dst 'w07-etw.slot'),('DF-W07-LOCAL-SLOT-V1 '+$id+[char]10),[Text.Encoding]::ASCII)
 $x=@{};foreach($k in $p.Keys){$x[$k]=$p[$k]};$x.Root=$dst
 return $x
}
# Execute the existing ordinary-file fixture under the actual retained loan.
# Only immutable fixture labels enter Python. No real endpoint or slot path.
$fixturePython=$env:DF_W07_FIXTURE_PYTHON
if(!$fixturePython){
 $exe=if($IsWindows){'python.exe'}else{'python3'}
 $fixturePython=(Get-Command $exe -CommandType Application|Select-Object -First 1).Source
}
$fixtureSource=Join-Path $PSScriptRoot 'test_file_original_custody.py'
$pinProof={ param($scope)
 $wire=$scope|ConvertTo-Json -Compress
 $result=@($wire | & $fixturePython -B -E -s -S $fixtureSource --r3-e2-fixture)
 if($LASTEXITCODE -ne 0 -or $result.Count -ne 1){throw 'R3_E2_FIXTURE_FAILED'}
 return ($result[0]|ConvertFrom-Json -AsHashtable)
}
# Exact public historical wrapper metadata from single-synthetic-attempt-result.json.
# Use it as data only. A reported failure is a veto, not an alternate verifier.
$heldR3='{"status":"CANDIDATE_HOLD_NO_RETRY","sibling_write_event_count":1,"native_started":true,"native_exit":6,"etl_write_events":null,"process_corroborated_write_events":null,"writer_attribution":"UNVERIFIED","audit_restored":true,"sacl_restored":true,"qualification":false}'
$badWriters=@(
 @{name='historic-hold';emit={ $heldR3 }},
 @{name='restoration';emit={ $pendingR3.Replace('CAPTURE_EXIT_ZERO_EVIDENCE_PENDING','RESTORATION_UNCONFIRMED_NO_RETRY') }},
 @{name='uncertain';emit={ $pendingR3.Replace('CAPTURE_EXIT_ZERO_EVIDENCE_PENDING','EXECUTION_HELD_NO_RETRY') }},
 @{name='postcondition';emit={ $pendingR3.Replace('CAPTURE_EXIT_ZERO_EVIDENCE_PENDING','POSTCONDITION_EVIDENCE_HOLD') }},
 @{name='unstarted';emit={ $pendingR3.Replace('"native_started":true','"native_started":false') }},
 @{name='nonzero';emit={ $pendingR3.Replace('"native_exit":0','"native_exit":6') }},
 @{name='coerced';emit={ $pendingR3.Replace('"native_exit":0','"native_exit":"0"') }},
 @{name='coerced-bool';emit={ $pendingR3.Replace('"native_started":true','"native_started":"true"') }},
 @{name='audit';emit={ $pendingR3.Replace('"audit_restored":true','"audit_restored":false') }},
 @{name='sacl';emit={ $pendingR3.Replace('"sacl_restored":true','"sacl_restored":false') }},
 @{name='self-certification';emit={ $pendingR3.Replace('"qualification":false','"qualification":true') }},
 @{name='unexpected';emit={ $pendingR3.Replace('CAPTURE_EXIT_ZERO_EVIDENCE_PENDING','UNKNOWN') }},
 @{name='missing';emit={ $pendingR3.Replace('"native_exit":0,','') }},
 @{name='duplicate';emit={ $pendingR3.Replace('"native_exit":0','"native_exit":6,"native_exit":0') }},
 @{name='array';emit={ '['+$pendingR3+']' }},
 @{name='extra-row';emit={ $heldR3; $pendingR3 }},
 @{name='malformed';emit={ 'broken' }},
 @{name='empty';emit={}}
)
$heldDenials=0
foreach($case in $badWriters){
 $trial=New-IsolatedCase
 try{
  Invoke-W07FileWithBrokerLease @trial -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter $case.emit -ReadIndependentTerminal {throw 'R3_HOLD_REACHED_READER'} -VerifyProtectedSameRunTerminal {throw 'R3_HOLD_REACHED_VERIFIER'}
  throw ('R3_VETO_MISSING '+$case.name)
 }catch{if($_.Exception.Message -cnotmatch '\AR3_WRITER_(HOLD|OUTCOME_INVALID)\z'){throw}}
 $path=Join-Path $trial.Root 'w07-etw.slot'
 foreach($lane in @('Q02','Q03_FILE','Q03_RT')){
  $other=$null
  try{
   $other=Enter-W07CaptureSlot $path $id $lane ('6'*32) ('7'*32)
   throw 'R3_FAILURE_DID_NOT_KEEP_HELD'
  }catch{
   if($_.Exception.Message -cne 'PREVIOUS_ATTEMPT_UNRESOLVED'){throw}
   $heldDenials++
  }finally{if($null -ne $other){Exit-W07CaptureSlot $other}}
 }
 $lines=@(Get-Content -LiteralPath $path)
 if($lines.Count -ne 2 -or $lines[1] -cne "HELD Q03_FILE $boot $batch"){throw 'R3_VETO_CHANGED_JOURNAL'}
}
# No 4663 observation is needed to reach the independent terminal check.
# Even a corroborated diagnostic cannot settle without independent evidence.
$observations=@(
 @{status='NO_RECORD_IN_FIXED_WINDOW';events=0;actors=0;attribution='UNVERIFIED'},
 @{status='EXACT_WRITE_ACCESS_OBSERVED_ATTRIBUTION_UNVERIFIED';events=1;actors=0;attribution='UNVERIFIED'},
 @{status='OBSERVED_WRITE_ACTOR_CORROBORATED_NOT_EXCLUSIVE';events=1;actors=1;attribution='OBSERVED_ACTOR_ONLY'}
)
foreach($observed in $observations){
 $trial=New-IsolatedCase
 $row=$pendingR3|ConvertFrom-Json -AsHashtable
 $row.status=$observed.status;$row.etl_write_events=$observed.events
 $row.process_corroborated_write_events=$observed.actors;$row.writer_attribution=$observed.attribution
 $wire=$row|ConvertTo-Json -Compress
 try{
  Invoke-W07FileWithBrokerLease @trial -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter { $wire } -ReadIndependentTerminal {} -VerifyProtectedSameRunTerminal {throw 'R3_NOT_A_TERMINAL'}
  throw 'R3_OBSERVATION_SETTLED'
 }catch{if($_.Exception.Message -cne 'INDEPENDENT_TERMINAL_UNAVAILABLE'){throw}}
 if(@(Get-Content -LiteralPath (Join-Path $trial.Root 'w07-etw.slot')).Count -ne 2){throw 'R3_OBSERVATION_CHANGED_JOURNAL'}
}
$wrong=New-IsolatedCase
try{Invoke-W07FileWithBrokerLease @wrong -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter $noEffectWriter -ReadIndependentTerminal {param($s) $v=& $pinProof $s;$v.attempt='4'*32;$v} -VerifyProtectedSameRunTerminal {throw 'cross-run should be refused before verifier'};throw 'mismatch was accepted'}catch{if($_.Exception.Message -cne 'TERMINAL_SCOPE_MISMATCH'){throw}}
if(@(Get-Content -LiteralPath (Join-Path $wrong.Root 'w07-etw.slot')).Count -ne 2){throw 'mismatched proof changed HELD'}
# No malformed proof may reach the commissioned verifier, even when the
# other binding fields are correct. Keep the durable record unmodified.
$malformed=@(
 @{pin='terminal_proof';value=$null},
 @{pin='terminal_proof';value=('0'*64)},
 @{pin='terminal_proof';value=(('C'*64)+[char]10)},
 @{pin='protected_original_readback';value=[string[]]@(('D'*64))},
 @{pin='protected_original_readback';value=42}
)
foreach($bad in $malformed){
 $invalid=New-IsolatedCase
 try{
  Invoke-W07FileWithBrokerLease @invalid -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter $noEffectWriter -ReadIndependentTerminal {
   param($s)
   $v=& $pinProof $s;$v[$bad.pin]=$bad.value;$v
  } -VerifyProtectedSameRunTerminal {throw 'malformed pin reached verifier'}
  throw 'malformed pin was accepted'
 }catch{if($_.Exception.Message -cne 'TERMINAL_OR_READBACK_PIN_MISSING'){throw}}
 $lines=@(Get-Content -LiteralPath (Join-Path $invalid.Root 'w07-etw.slot'))
 if($lines.Count -ne 2 -or $lines[1] -cne "HELD Q03_FILE $boot $batch"){throw 'malformed proof changed HELD'}
}
# A writer must return the same live R1 lease. A changed lane must not
# even reach the independent reader; leave the original FILE HELD intact.
$drift=New-IsolatedCase
try{
 Invoke-W07FileWithBrokerLease @drift -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter {
  param($borrowed) $borrowed.lane='Q03_RT'
 } -ReadIndependentTerminal {throw 'LEASE_DRIFT_REACHED_READER'} -VerifyProtectedSameRunTerminal {throw 'LEASE_DRIFT_REACHED_VERIFIER'}
 throw 'LEASE_DRIFT_ACCEPTED'
}catch{if($_.Exception.Message -cne 'R1_LEASE_SCOPE_MISMATCH'){throw}}
$driftLines=@(Get-Content -LiteralPath (Join-Path $drift.Root 'w07-etw.slot'))
if($driftLines.Count -ne 2 -or $driftLines[1] -cne "HELD Q03_FILE $boot $batch"){throw 'LEASE_DRIFT_CHANGED_JOURNAL'}
# A verifier may not return an altered lease to Complete even if it
# otherwise claims success. Its boolean alone is insufficient.
$changed=New-IsolatedCase
try{
 Invoke-W07FileWithBrokerLease @changed -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter $noEffectWriter -ReadIndependentTerminal $pinProof -VerifyProtectedSameRunTerminal {
  param($borrowed,$evidence) $borrowed.attempt='5'*32;$true
 }
 throw 'CHANGED_VERIFIER_LEASE_ACCEPTED'
}catch{if($_.Exception.Message -cne 'R1_LEASE_SCOPE_MISMATCH'){throw}}
$changedLines=@(Get-Content -LiteralPath (Join-Path $changed.Root 'w07-etw.slot'))
if($changedLines.Count -ne 2 -or $changedLines[1] -cne "HELD Q03_FILE $boot $batch"){throw 'VERIFIER_LEASE_DRIFT_CHANGED_JOURNAL'}
# A verifier's affirmative return cannot switch the independently read
# terminal or alter its original proof while the R1 lease remains intact.
$evidenceDrift=0
foreach($field in @('attempt','terminal_proof','protected_original_readback')){
 $trial=New-IsolatedCase
 try{
  Invoke-W07FileWithBrokerLease @trial -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter $noEffectWriter -ReadIndependentTerminal $pinProof -VerifyProtectedSameRunTerminal {
   param($borrowed,$evidence)
   $evidence[$field]='9' * $evidence[$field].Length
   $true
  }
  throw 'CHANGED_VERIFIER_TERMINAL_ACCEPTED'
 }catch{if($_.Exception.Message -cnotin @('TERMINAL_SCOPE_MISMATCH','TERMINAL_PIN_CHANGED')){throw}}
 $lines=@(Get-Content -LiteralPath (Join-Path $trial.Root 'w07-etw.slot'))
 if($lines.Count -ne 2 -or $lines[1] -cne "HELD Q03_FILE $boot $batch"){throw 'VERIFIER_EVIDENCE_DRIFT_CHANGED_JOURNAL'}
 $evidenceDrift++
}
$deny=New-IsolatedCase
try{Invoke-W07FileWithBrokerLease @deny -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter $noEffectWriter -ReadIndependentTerminal $pinProof -VerifyProtectedSameRunTerminal {$false};throw 'verifier denial ignored'}catch{if($_.Exception.Message -cne 'TERMINAL_UNVERIFIED'){throw}}
if(@(Get-Content -LiteralPath (Join-Path $deny.Root 'w07-etw.slot')).Count -ne 2){throw 'denial changed HELD'}
# A legacy bare pair of proof pins, a stale bridge or a changed assembly
# must never settle, even when the fixture verifier replies affirmatively.
$bridgeFailures=0
foreach($variant in @('missing','foreign','drift')){
 $trial=New-IsolatedCase
 $calls=@{verify=0}
 try{
  Invoke-W07FileWithBrokerLease @trial -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter $noEffectWriter -ReadIndependentTerminal {
   param($s)
   $v=& $pinProof $s
   if($variant -ceq 'missing'){$v.Remove('r3_e2')}
   if($variant -ceq 'foreign'){$v.r3_e2=$v.r3_e2.Replace($batch,('4'*32))}
   return $v
  } -VerifyProtectedSameRunTerminal {
   param($borrowed,$evidence)
   $calls.verify++
   $i=$evidence.r3_e2.Length-192
   $evidence.r3_e2=$evidence.r3_e2.Remove($i,64).Insert($i,('f'*64))
   $true
  }
  throw 'R3_E2_INCONSISTENT_SETTLEMENT'
 }catch{if($_.Exception.Message -cne 'R3_E2_FRAME_MISMATCH'){throw}}
 $lines=@(Get-Content -LiteralPath (Join-Path $trial.Root 'w07-etw.slot'))
 if($lines.Count -ne 2 -or $lines[1] -cne "HELD Q03_FILE $boot $batch" -or
    $calls.verify -ne [int]($variant -ceq 'drift')){throw 'R3_E2_HOLD_CHANGED'}
 $bridgeFailures++
}
$good=New-IsolatedCase
$fixtureExpectedRouteDigest=$p.RouteDigest
$assertPinned={param($s)
 if(!$s.IsReadOnly -or $s.attempt -cne $batch -or $s.route_digest -cne $fixtureExpectedRouteDigest){
  throw 'callbacks must share the immutable attempt and route'
 }
}
$out=Invoke-W07FileWithBrokerLease @good -ConfirmCommissionedTerminal {
 param($s) & $assertPinned $s; & $ready
} -VerifyAndConsumeQualifiedGrant {
 param($s) & $assertPinned $s; & $fakeGrant
} -InvokePinnedWriter $noEffectWriter -ReadIndependentTerminal {
 param($s) & $assertPinned $s; & $pinProof $s
} -VerifyProtectedSameRunTerminal $verifier
if($out.terminal_disposition -cne 'SETTLED_BY_VERIFIED_TERMINAL' -or $out.acceptance -or @(Get-Content -LiteralPath (Join-Path $good.Root 'w07-etw.slot')).Count -ne 3){throw 'qualified fixture did not settle'}
[ordered]@{fixture_only=$true;r3_e2_bound=$true;r3_e2_holds=$bridgeFailures;verifier_evidence_drift_held=$evidenceDrift;r3_vetoes=$badWriters.Count;r3_cross_lane_holds=$heldDenials;r3_observations_not_terminal=$observations.Count;unready_endpoint_prevented_reservation=$true;missing_terminal_preserved_held=$true;wrong_attempt_preserved_held=$true;verifier_denial_preserved_held=$true;matching_fixture_appended_settled=$true;immutable_scope_checked_at_three_ports=$true;lease_drift_refused_before_read=$true;verifier_drift_preserved_held=$true;malformed_pins_preserved_held=$malformed.Count;etw_started=$false;production_terminal_bound=$false;actual_etl_read=$false}|ConvertTo-Json -Compress
