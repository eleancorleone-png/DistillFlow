Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'Shared-W07LaneLease.ps1')

# Invoke-WriterR3-Successor.ps1 reports several failures as JSON, not
# exceptions. Only propagate a veto here: a diagnostic cannot authenticate
# terminal evidence, qualify FILE, or discharge a retained R1 lease.
function Assert-W07R3WriterReturned {
 [CmdletBinding()]
 param([AllowEmptyCollection()][AllowNull()][object[]]$Rows)
 $ErrorActionPreference='Stop'
 if($null -eq $Rows -or $Rows.Count -ne 1 -or $Rows[0] -isnot [string]){
  throw 'R3_WRITER_OUTCOME_INVALID'
 }
 $doc=$null
 try{
  # Use the actual single JSON object, not ConvertFrom-Json's pipeline
  # unwrapping or its last-write-wins treatment of duplicate fields.
  $doc=[System.Text.Json.JsonDocument]::Parse($Rows[0])
  $row=[Collections.Generic.Dictionary[string,System.Text.Json.JsonElement]]::new([StringComparer]::Ordinal)
  foreach($property in $doc.RootElement.EnumerateObject()){
   $row.Add($property.Name,$property.Value)
  }
  $keys=@('status','sibling_write_event_count','native_started','native_exit',
          'etl_write_events','process_corroborated_write_events','writer_attribution',
          'audit_restored','sacl_restored','qualification')
  if($row.Count -ne $keys.Count){throw 'shape'}
  foreach($k in $keys){if(!$row.ContainsKey($k)){throw 'shape'}}
  # These fields are diagnostic only. Check wire types, not thresholds.
  foreach($name in @('sibling_write_event_count','etl_write_events','process_corroborated_write_events')){
   if($row[$name].ValueKind -ne [System.Text.Json.JsonValueKind]::Null){
    $null=$row[$name].GetInt32()
   }
  }
  if($row['writer_attribution'].ValueKind -ne [System.Text.Json.JsonValueKind]::String){throw 'shape'}
  $status=$row['status'].GetString()
  $returned=$status -cmatch '\A(?:CAPTURE_EXIT_ZERO_EVIDENCE_PENDING|NO_RECORD_IN_FIXED_WINDOW|EXACT_WRITE_ACCESS_OBSERVED_ATTRIBUTION_UNVERIFIED|OBSERVED_WRITE_ACTOR_CORROBORATED_NOT_EXCLUSIVE)\z' -and
    $row['native_started'].GetBoolean() -and $row['native_exit'].GetInt32() -eq 0 -and
    $row['audit_restored'].GetBoolean() -and $row['sacl_restored'].GetBoolean() -and
    !$row['qualification'].GetBoolean()
 }catch{
  # Never echo raw diagnostics or paths into an exception receipt.
  throw 'R3_WRITER_OUTCOME_INVALID'
 }finally{if($null -ne $doc){$doc.Dispose()}}
 if(!$returned){throw 'R3_WRITER_HOLD'}
}

function Invoke-W07FileWithBrokerLease {
 [CmdletBinding()]
 param([Parameter(Mandatory)][string]$Root,
       [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Anchor,
       [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Boot,
       [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Batch,
       [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string]$History,
       [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string]$TicketDigest,
       [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string]$RouteDigest,
       [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string]$WindowDigest,
       [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string]$ImageDigest,
       [Parameter(Mandatory)][scriptblock]$VerifyAndConsumeQualifiedGrant,
       [Parameter(Mandatory)][scriptblock]$InvokePinnedWriter,
       [Parameter(Mandatory)][scriptblock]$ConfirmCommissionedTerminal,
       [Parameter(Mandatory)][scriptblock]$ReadIndependentTerminal,
       [Parameter(Mandatory)][scriptblock]$VerifyProtectedSameRunTerminal)
 $ErrorActionPreference='Stop'
 # Endpoints are trusted installation dependencies, never CLI requests.
 # Reject noncanonical boot/attempt IDs before querying any endpoint. The
 # native R1 primitive requires lowercase IDs; PowerShell ValidatePattern
 # defaults to case-insensitive matching and $ permits a trailing newline.
 if($Boot -cnotmatch '\A[a-f0-9]{32}\z' -or $Batch -cnotmatch '\A[a-f0-9]{32}\z' -or
    $WindowDigest -cnotmatch '\A[a-fA-F0-9]{64}\z' -or $ImageDigest -cnotmatch '\A[a-fA-F0-9]{64}\z'){
    throw 'INVALID_BINDING'
 }
 # Hold the exact route, history, ticket and exclusive journal across
 # readiness, grant, durable reservation, writer and settlement. This does
 # not activate any parked lane or replace separately verified authority.
 $snapshot=Open-W07SuccessorSnapshot -Root $Root -ExpectedAnchor $Anchor -ExpectedHistory $History -ExpectedTicketDigest $TicketDigest -ExpectedRouteDigest $RouteDigest -ExclusiveJournal
 try{
  # Keep one immutable scope from admission to terminal verification. The
  # callbacks receive values to bind, not a mutable copy of broker state.
  $scope=([System.Collections.Specialized.OrderedDictionary]([ordered]@{
    lane='Q03_FILE';anchor=$Anchor;boot=$Boot;attempt=$Batch;history=$History
    route_digest=$RouteDigest;candidate_ticket=$TicketDigest;image_digest=$ImageDigest
    coordination_window=$WindowDigest
  })).AsReadOnly()
  $readiness=@(& $ConfirmCommissionedTerminal $scope)
  if($readiness.Count -ne 1 -or $readiness[0] -isnot [string] -or
     $readiness[0] -cne 'COMMISSIONED_TERMINAL_AND_PROTECTED_READER_CURRENT'){
    throw 'TERMINAL_ENDPOINT_NOT_READY'
  }
  $verdict=@(& $VerifyAndConsumeQualifiedGrant $scope)
  # No configured default. A signed observation, fixture or missing response
  # must not be mapped to a grant by the authority adapter.
  if($verdict.Count -ne 1 -or $verdict[0] -isnot [string] -or
     $verdict[0] -cne 'ADMITTED_AND_CONSUMED_FOR_EXACT_SCOPE'){throw 'QUALIFIED_GRANT_NOT_CONSUMED'}
  # Reuse the R1 flush and readback primitives on this SAME stream.
  # Enter-W07CaptureSlot would close/reopen the exclusion boundary here.
  # Any failure after consumption is a hold, never an invitation to retry.
  $journal=$snapshot.journal
  Assert-W07PristineSuccessorJournal $journal $Anchor
  Add-W07SlotJournalLine $journal ('HELD Q03_FILE '+$Boot+' '+$Batch)
  $lease=[pscustomobject]@{stream=$journal;lane='Q03_FILE';boot_binding=$Boot;attempt=$Batch;anchor_id=$Anchor;settled=$false}
  $binding=@{Scope=$scope;AnchorPath=(Join-Path $Root 'w07-etw.slot');ExpectedStream=$journal}
  Assert-W07LaneLease -Lease $lease @binding
  $writer=@(& $InvokePinnedWriter $lease)
  Assert-W07LaneLease -Lease $lease @binding
  Assert-W07R3WriterReturned -Rows $writer
  # Read terminal evidence from the independently commissioned endpoint.
  # The writer's stdout/exit and the caller's request are not authority.
  $terminal=@(& $ReadIndependentTerminal $scope)
  if($terminal.Count -ne 1 -or $terminal[0] -isnot [System.Collections.IDictionary]){throw 'INDEPENDENT_TERMINAL_UNAVAILABLE'}
  $e=$terminal[0]
  foreach($k in @('lane','anchor','boot','attempt','history','route_digest','candidate_ticket','image_digest','coordination_window')){
    if($e[$k] -isnot [string] -or $e[$k] -cne $scope[$k]){throw 'TERMINAL_SCOPE_MISMATCH'}
  }
  foreach($k in @('terminal_proof','protected_original_readback')){
    $pin=$e[$k]
    if($pin -isnot [string] -or $pin -cnotmatch '\A[a-fA-F0-9]{64}\z' -or $pin -match '\A0+\z'){
      throw 'TERMINAL_OR_READBACK_PIN_MISSING'
    }
  }
  # Pass only the authenticated terminal endpoint plus its verifier to R1.
  # Cryptographic and control-domain checks are in the commissioned verifier.
  Assert-W07LaneLease -Lease $lease @binding
  Complete-W07CaptureSlot -Lease $lease -VerifyTerminal {
    param($retained,$evidence)
    $reply=@(& $VerifyProtectedSameRunTerminal $retained $evidence)
    Assert-W07LaneLease -Lease $retained @binding
    # Preserve R1's strict one-boolean contract, including array rejection.
    if($reply.Count -ne 1 -or $reply[0] -isnot [bool]){return $false}
    return $reply[0]
  } -Evidence $e
  [pscustomobject]@{terminal_disposition='SETTLED_BY_VERIFIED_TERMINAL';writer_result=$writer;acceptance=$false}
 } finally {
  # As with Exit-W07CaptureSlot, disposal never clears a durable HELD.
  foreach($stream in $snapshot.streams){$stream.Dispose()}
 }
}
