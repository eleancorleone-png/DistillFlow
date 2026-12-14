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
        $S.ReadExactly($bytes)
        return ,$bytes
    }
    function Read-PinnedJson([IO.FileStream]$S,[string]$Digest) {
        $bytes=Read-HeldMember $S
        if([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)) -ine $Digest) {throw 'PINNED_MEMBER_DIGEST_MISMATCH'}
        return [Text.UTF8Encoding]::new($false,$true).GetString($bytes) | ConvertFrom-Json -AsHashtable
    }
    try{
        $ticket=Read-PinnedJson (Open-HeldMember 'cutover.private.json' 8192) $ExpectedTicketDigest
        if ($ticket.type -cne 'W07_SLOT_MIGRATION_CANDIDATE_ONLY' -or
            $ticket.active -isnot [bool] -or $ticket.active -or
            $ticket.capture_permitted -isnot [bool] -or $ticket.capture_permitted -or
            $ticket.held_attempt_preserved -isnot [bool] -or !$ticket.held_attempt_preserved -or
            $ticket.candidate_id -cne $ExpectedAnchor -or $ticket.old_journal_sha256 -ine $ExpectedHistory) {
            throw 'CANDIDATE_NOT_PINNED_PARKED'
        }
        $archive=Open-HeldMember 'original-slot.private.snapshot' 1048576
        if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($archive)) -ine $ExpectedHistory) {
            throw 'SAVED_HISTORY_MISMATCH'
        }
        $journal=[Text.UTF8Encoding]::new($false,$true).GetString((Read-HeldMember (Open-HeldMember 'w07-etw.slot' 1048576)))
        if($journal -cne ('DF-W07-LOCAL-SLOT-V1 '+$ExpectedAnchor+[char]10)){throw 'SUCCESSOR_JOURNAL_NOT_PRISTINE'}
        $route=Read-PinnedJson (Open-HeldMember 'shared-entry.parked.json' 8192) $ExpectedRouteDigest
        if ($route.schema -cne 'W07_SUCCESSOR_SHARED_ENTRY_PARKED_V1' -or $route.anchor -cne $ExpectedAnchor -or
            $route.history_sha256 -ine $ExpectedHistory -or $route.capture_permitted -isnot [bool] -or
            $route.capture_permitted -or $route.lanes -isnot [System.Collections.IDictionary] -or $route.lanes.Count -ne 3) {
            throw 'ROUTE_NOT_PINNED_PARKED'
        }
        foreach($l in @('Q02','Q03_FILE','Q03_RT')) {
            if($route.lanes.Keys -cnotcontains $l -or $route.lanes[$l] -cne 'PARKED') {throw 'INVALID_LANE_SET'}
        }
        return [pscustomobject]@{lane=$Lane;state='PARKED';real_successor_pin_verified=$true;capture_permitted=$false}
    } finally {foreach($s in $streams){$s.Dispose()}}
}
