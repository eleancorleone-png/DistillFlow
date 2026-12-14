Set-StrictMode -Version Latest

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
 # This is an internal service composition function. The two ports must be
 # resolved by the commissioned process, never from an external CLI request.
 # The parked route cannot authorize an effect; its held handle merely binds
 # the candidate, history, and exclusion of the other lanes for this operation.
 $routeFile=Join-Path $Root 'shared-entry.parked.json'
 $routeItem=Get-Item -LiteralPath $routeFile -Force
 if($routeItem.PSIsContainer -or ($routeItem.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'INVALID_ROUTE_OBJECT'}
 $routeHold=[IO.File]::Open($routeFile,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
 $lease=$null
 try{
  if([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($routeHold)) -ine $RouteDigest){throw 'ROUTE_PIN_MISMATCH'}
  $p=@{Root=$Root;ExpectedAnchor=$Anchor;ExpectedHistory=$History;ExpectedTicketDigest=$TicketDigest;ExpectedRouteDigest=$RouteDigest}
  foreach($lane in @('Q02','Q03_FILE','Q03_RT')){
   $r=Get-W07SuccessorParkedAdmission @p -Lane $lane
   if($r.state -cne 'PARKED' -or $r.capture_permitted){throw 'EXCLUSION_NOT_VERIFIED'}
  }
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
  # The native slot revalidates its anchor and a durable unambiguous HELD.
  # The grant is already consumed even if the reservation fails. Never retry.
  $lease=Enter-W07CaptureSlot -Anchor (Join-Path $Root 'w07-etw.slot') -ExpectedAnchorId $Anchor -Lane 'Q03_FILE' -BootBinding $Boot -Attempt $Batch
  $writer=@(& $InvokePinnedWriter $lease)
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
  Complete-W07CaptureSlot -Lease $lease -VerifyTerminal $VerifyProtectedSameRunTerminal -Evidence $e
  [pscustomobject]@{terminal_disposition='SETTLED_BY_VERIFIED_TERMINAL';writer_result=$writer;acceptance=$false}
 } finally {
  if($null -ne $lease){Exit-W07CaptureSlot $lease}
  $routeHold.Dispose()
 }
}
