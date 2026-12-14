[CmdletBinding()]
param([Parameter(Mandatory)][string]$Root,
      [Parameter(Mandatory)][string]$Anchor,
      [Parameter(Mandatory)][string]$History,
      [Parameter(Mandatory)][string]$TicketDigest,
      [Parameter(Mandatory)][string]$RouteDigest,
      [Parameter(Mandatory)][string]$ImagePath)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'Get-W07SuccessorParkedAdmission.ps1')
$p=@{Root=$Root;ExpectedAnchor=$Anchor;ExpectedHistory=$History;ExpectedTicketDigest=$TicketDigest;ExpectedRouteDigest=$RouteDigest}
foreach($lane in @('Q02','Q03_FILE','Q03_RT')){
  $actual=Get-W07SuccessorParkedAdmission @p -Lane $lane
  if($actual.state -cne 'PARKED' -or $actual.capture_permitted){throw 'NOT_PARKED'}
}
# Reuse exact historical parent and its pinned corrected native writer; the
# original parent exits in -ProbeNative before reading or writing any slot.
$out=& (Join-Path $PSScriptRoot 'Invoke-WriterR3-Once.ps1') -ProbeNative -ImagePath $ImagePath
$probe=$out | ConvertFrom-Json
if($probe.mode -cne 'NATIVE_PROBE_ONLY' -or $probe.effects -ne $false -or
   $probe.etw_started -ne $false -or $probe.slot_touched -ne $false){throw 'WRITER_PROBE_NOT_VERIFIED'}
[ordered]@{successor_route_verified=$true;reused_parent_and_writer_preflight=$true;no_effect=$true;start_trace_called=$false;production_admission=$false}|ConvertTo-Json -Compress
