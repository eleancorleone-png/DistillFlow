Set-StrictMode -Version Latest

# Shared successor entry for parked preflight. No branch can issue a capture
# permit, append HELD, settle history, or activate a successor.
function Get-W07SuccessorParkedAdmission {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Root,
          [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$ExpectedAnchor,
          [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$ExpectedHistory,
          [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$ExpectedTicketDigest,
          [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$ExpectedRouteDigest,
          [Parameter(Mandatory)][ValidateSet('Q02','Q03_FILE','Q03_RT')][string]$Lane)
    $ErrorActionPreference='Stop'
    if ($Lane -cnotin @('Q02','Q03_FILE','Q03_RT')) {throw 'UNKNOWN_LANE'}
    $snapshot=Open-W07SuccessorSnapshot -Root $Root -ExpectedAnchor $ExpectedAnchor -ExpectedHistory $ExpectedHistory -ExpectedTicketDigest $ExpectedTicketDigest -ExpectedRouteDigest $ExpectedRouteDigest
    try {
        return [pscustomobject]@{lane=$Lane;state='PARKED';real_successor_pin_verified=$true;capture_permitted=$false}
    } finally {foreach($s in $snapshot.streams){$s.Dispose()}}
}

# Internal broker primitive, not an approval or a reservation. Only the
# dispatch path needs a writable exclusive journal. The public parked reader
# above retains its original read-only behaviour and never returns handles.
function Open-W07SuccessorSnapshot {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Root,
          [Parameter(Mandatory)][string]$ExpectedAnchor,
          [Parameter(Mandatory)][string]$ExpectedHistory,
          [Parameter(Mandatory)][string]$ExpectedTicketDigest,
          [Parameter(Mandatory)][string]$ExpectedRouteDigest,
          [switch]$ExclusiveJournal)
    $ErrorActionPreference='Stop'
    if ($ExpectedAnchor -cnotmatch '\A[a-f0-9]{32}\z' -or
        $ExpectedHistory -cnotmatch '\A[a-fA-F0-9]{64}\z' -or
        $ExpectedTicketDigest -cnotmatch '\A[a-fA-F0-9]{64}\z' -or
        $ExpectedRouteDigest -cnotmatch '\A[a-fA-F0-9]{64}\z') {throw 'INVALID_BINDING'}
    $dir=Get-Item -LiteralPath $Root -Force
    if (!$dir.PSIsContainer -or $dir.FullName -cne $Root -or
        $dir.Name -cne ('DF-W07-Isolated-Slot-Candidate-'+$ExpectedAnchor)) {throw 'UNEXPECTED_SUCCESSOR_ROOT'}
    for($d=$dir;$d;$d=$d.Parent) {
        if ($d.Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'REDIRECTED_ROOT'}
    }
    $streams=[Collections.Generic.List[IO.FileStream]]::new()
    function Open-HeldMember([string]$Name,[long]$Limit) {
        $path=Join-Path $dir.FullName $Name
        $item=Get-Item -LiteralPath $path -Force
        if($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw 'REDIRECTED_MEMBER'}
        $s=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
        $streams.Add($s)
        if($s.Length -lt 1 -or $s.Length -gt $Limit) {throw 'BAD_MEMBER_LENGTH'}
        return $s
    }
    function Read-HeldMember([IO.FileStream]$S){
        $bytes=[byte[]]::new([int]$S.Length)
        $S.ReadExactly($bytes,0,$bytes.Length)
        return ,$bytes
    }
    function Read-PinnedJson([IO.FileStream]$S,[string]$Digest,[string]$PinError='PINNED_MEMBER_DIGEST_MISMATCH') {
        $bytes=Read-HeldMember $S
        if([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)) -ine $Digest) {throw $PinError}
        return [Text.UTF8Encoding]::new($false,$true).GetString($bytes) | ConvertFrom-Json -AsHashtable
    }
    $keep=$false
    try{
        $ticket=Read-PinnedJson (Open-HeldMember 'cutover.private.json' 8192) $ExpectedTicketDigest
        if ($ticket.type -isnot [string] -or $ticket.type -cne 'W07_SLOT_MIGRATION_CANDIDATE_ONLY' -or
            $ticket.active -isnot [bool] -or $ticket.active -or
            $ticket.capture_permitted -isnot [bool] -or $ticket.capture_permitted -or
            $ticket.held_attempt_preserved -isnot [bool] -or !$ticket.held_attempt_preserved -or
            $ticket.candidate_id -isnot [string] -or $ticket.old_journal_sha256 -isnot [string] -or
            $ticket.candidate_id -cne $ExpectedAnchor -or $ticket.old_journal_sha256 -ine $ExpectedHistory) {
            throw 'CANDIDATE_NOT_PINNED_PARKED'
        }
        $archive=Open-HeldMember 'original-slot.private.snapshot' 1048576
        if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($archive)) -ine $ExpectedHistory) {
            throw 'SAVED_HISTORY_MISMATCH'
        }
        if($ExclusiveJournal){
            $journal=Open-W07SlotAnchor (Join-Path $dir.FullName 'w07-etw.slot')
            $streams.Add($journal)
        } else {
            $journal=Open-HeldMember 'w07-etw.slot' 1048576
        }
        Assert-W07PristineSuccessorJournal $journal $ExpectedAnchor
        $routeError=if($ExclusiveJournal){'ROUTE_PIN_MISMATCH'}else{'PINNED_MEMBER_DIGEST_MISMATCH'}
        $route=Read-PinnedJson (Open-HeldMember 'shared-entry.parked.json' 8192) $ExpectedRouteDigest $routeError
        if ($route.schema -isnot [string] -or $route.anchor -isnot [string] -or $route.history_sha256 -isnot [string] -or
            $route.schema -cne 'W07_SUCCESSOR_SHARED_ENTRY_PARKED_V1' -or $route.anchor -cne $ExpectedAnchor -or
            $route.history_sha256 -ine $ExpectedHistory -or $route.capture_permitted -isnot [bool] -or
            $route.capture_permitted -or $route.lanes -isnot [System.Collections.IDictionary] -or $route.lanes.Count -ne 3) {
            throw 'ROUTE_NOT_PINNED_PARKED'
        }
        foreach($l in @('Q02','Q03_FILE','Q03_RT')) {
            if($route.lanes.Keys -cnotcontains $l -or $route.lanes[$l] -isnot [string] -or $route.lanes[$l] -cne 'PARKED') {throw 'INVALID_LANE_SET'}
        }
        $snapshot=[pscustomobject]@{streams=$streams;journal=$journal}
        $keep=$true
        return $snapshot
    } finally {if(!$keep){foreach($s in $streams){$s.Dispose()}}}
}

function Assert-W07PristineSuccessorJournal([IO.FileStream]$Stream,[string]$ExpectedAnchor) {
    $header=[Text.Encoding]::ASCII.GetBytes('DF-W07-LOCAL-SLOT-V1 '+$ExpectedAnchor+[char]10)
    if($Stream.Length -ne $header.Length){throw 'SUCCESSOR_JOURNAL_NOT_PRISTINE'}
    $bytes=[byte[]]::new($header.Length)
    $Stream.Position=0
    $Stream.ReadExactly($bytes,0,$bytes.Length)
    for($i=0;$i -lt $header.Length;$i++){
        if($bytes[$i] -ne $header[$i]){throw 'SUCCESSOR_JOURNAL_NOT_PRISTINE'}
    }
}
