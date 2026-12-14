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
$noEffectWriter={ param($lease) 'ordinary synthetic writer result' }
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
$pinProof={ param($scope)
 $v=@{};foreach($k in $scope.Keys){$v[$k]=$scope[$k]};$v['terminal_proof']='C'*64;$v['protected_original_readback']='D'*64;return $v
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
$deny=New-IsolatedCase
try{Invoke-W07FileWithBrokerLease @deny -ConfirmCommissionedTerminal $ready -VerifyAndConsumeQualifiedGrant $fakeGrant -InvokePinnedWriter $noEffectWriter -ReadIndependentTerminal $pinProof -VerifyProtectedSameRunTerminal {$false};throw 'verifier denial ignored'}catch{if($_.Exception.Message -cne 'TERMINAL_UNVERIFIED'){throw}}
if(@(Get-Content -LiteralPath (Join-Path $deny.Root 'w07-etw.slot')).Count -ne 2){throw 'denial changed HELD'}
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
[ordered]@{fixture_only=$true;unready_endpoint_prevented_reservation=$true;missing_terminal_preserved_held=$true;wrong_attempt_preserved_held=$true;verifier_denial_preserved_held=$true;matching_fixture_appended_settled=$true;immutable_scope_checked_at_three_ports=$true;lease_drift_refused_before_read=$true;verifier_drift_preserved_held=$true;malformed_pins_preserved_held=$malformed.Count;etw_started=$false;production_terminal_bound=$false;actual_etl_read=$false}|ConvertTo-Json -Compress
