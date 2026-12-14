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
       [Parameter(Mandatory)][scriptblock]$InvokePinnedWriter)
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
  $scope=[ordered]@{lane='Q03_FILE';anchor=$Anchor;boot=$Boot;attempt=$Batch;history=$History;route_digest=$RouteDigest;candidate_ticket=$TicketDigest;image_digest=$ImageDigest;coordination_window=$WindowDigest}
  $verdict=@(& $VerifyAndConsumeQualifiedGrant $scope)
  # No configured default. A signed observation, fixture or missing response
  # must not be mapped to a grant by the authority adapter.
  if($verdict.Count -ne 1 -or $verdict[0] -isnot [string] -or
     $verdict[0] -cne 'ADMITTED_AND_CONSUMED_FOR_EXACT_SCOPE'){throw 'QUALIFIED_GRANT_NOT_CONSUMED'}
  # The native slot revalidates its anchor and a durable unambiguous HELD.
  # The grant is already consumed even if the reservation fails. Never retry.
  $lease=Enter-W07CaptureSlot -Anchor (Join-Path $Root 'w07-etw.slot') -ExpectedAnchorId $Anchor -Lane 'Q03_FILE' -BootBinding $Boot -Attempt $Batch
  & $InvokePinnedWriter $lease
 } finally {
  if($null -ne $lease){Exit-W07CaptureSlot $lease}
  $routeHold.Dispose()
 }
}
