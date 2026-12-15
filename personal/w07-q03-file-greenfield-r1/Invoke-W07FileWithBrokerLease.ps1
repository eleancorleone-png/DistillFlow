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

# FILE assembly is an immutable scalar delivered to the protected verifier.
# It is not authority. The verifier must resolve and authenticate the complete
# native return, E2 enrollment, original effect, bundle and both proofs.
function Get-W07FileAssemblyFrame {
 param([Collections.IDictionary]$Scope,[Collections.IDictionary]$Evidence,[string]$Prior)
 $frame=$Evidence['r3_e2']
 $prefix='DF.W07.Q03.FILE.R3_E2.R1:'
 foreach($key in @('anchor','boot','attempt','history','route_digest','candidate_ticket','image_digest','coordination_window')){
    $prefix+=$Scope[$key].ToLowerInvariant()
 }
 # Seven nonzero native/assembly pins, then both *separate* protected pins.
 if($frame -isnot [string] -or $frame.Length -ne $prefix.Length+576 -or
    !$frame.StartsWith($prefix,[StringComparison]::Ordinal)){
    throw 'R3_E2_FRAME_MISMATCH'
 }
 for($i=0;$i -lt 9;$i++){
    $part=$frame.Substring($prefix.Length+64*$i,64)
    if($part -cnotmatch '\A[a-f0-9]{64}\z' -or $part -cmatch '\A0+\z'){
        throw 'R3_E2_FRAME_MISMATCH'
    }
 }
 $refs=$Evidence['terminal_proof']+$Evidence['protected_original_readback']
 if(!$frame.EndsWith($refs.ToLowerInvariant(),[StringComparison]::Ordinal) -or
    ($Prior -and ![string]::Equals($frame,$Prior,[StringComparison]::Ordinal))){
    throw 'R3_E2_FRAME_MISMATCH'
 }
 return $frame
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
       [Parameter(Mandatory)][scriptblock]$VerifyProtectedSameRunTerminal,
       [ValidateNotNull()][scriptblock]$VerifyPositiveHandoff)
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
     ![string]::Equals($readiness[0],'COMMISSIONED_TERMINAL_AND_PROTECTED_READER_CURRENT',[StringComparison]::Ordinal)){
    throw 'TERMINAL_ENDPOINT_NOT_READY'
  }
  $verdict=@(& $VerifyAndConsumeQualifiedGrant $scope)
  # No configured default. A signed observation, fixture or missing response
  # must not be mapped to a grant by the authority adapter.
  if($verdict.Count -ne 1 -or $verdict[0] -isnot [string] -or
     ![string]::Equals($verdict[0],'ADMITTED_AND_CONSUMED_FOR_EXACT_SCOPE',[StringComparison]::Ordinal)){throw 'QUALIFIED_GRANT_NOT_CONSUMED'}
  # Reuse the R1 flush and readback primitives on this SAME stream.
  # Enter-W07CaptureSlot would close/reopen the exclusion boundary here.
  # Any failure after consumption is a hold, never an invitation to retry.
  $journal=$snapshot.journal
  Assert-W07PristineSuccessorJournal $journal $Anchor
  Add-W07SlotJournalLine $journal ('HELD Q03_FILE '+$Boot+' '+$Batch)
  $lease=[pscustomobject]@{stream=$journal;lane='Q03_FILE';boot_binding=$Boot;attempt=$Batch;anchor_id=$Anchor;settled=$false}
  $binding=@{Scope=$scope;AnchorPath=(Join-Path $Root 'w07-etw.slot');ExpectedStream=$journal}
  if($PSBoundParameters.ContainsKey('VerifyPositiveHandoff')){
    $binding.VerifyPositiveHandoff=$VerifyPositiveHandoff
  }
  Invoke-W07RetainedLane -Lease $lease @binding -InvokeBorrower $InvokePinnedWriter `
      -ReadIndependentTerminal $ReadIndependentTerminal `
      -VerifyProtectedSameRunTerminal $VerifyProtectedSameRunTerminal
 } finally {
  # As with Exit-W07CaptureSlot, disposal never clears a durable HELD.
  foreach($stream in $snapshot.streams){$stream.Dispose()}
 }
}
