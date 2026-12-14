Set-StrictMode -Version Latest

# Shared R1 cooperative interlock check, not an issuer, terminal verifier
# or authorization to dispatch. Resolve the scope, path and stream from the
# original broker state, never by copying fields from a returning borrower.
# Succeeds silently; preserves the caller's cursor and never opens a path.
function Assert-W07LaneLease {
    [CmdletBinding()]
    param([Parameter(Mandatory)]$Lease,
          [Parameter(Mandatory)][Collections.IDictionary]$Scope,
          [Parameter(Mandatory)][string]$AnchorPath,
          [Parameter(Mandatory)][IO.FileStream]$ExpectedStream)
    $ErrorActionPreference='Stop'
    if($Scope['lane'] -isnot [string] -or $Scope['lane'] -cnotmatch '\A(?:Q02|Q03_FILE|Q03_RT)\z'){
        throw 'R1_INVALID_LANE'
    }
    foreach($field in @('anchor','boot','attempt')){
        if($Scope[$field] -isnot [string] -or $Scope[$field] -cnotmatch '\A[a-f0-9]{32}\z'){
            throw 'R1_INVALID_BINDING'
        }
    }
    if(![object]::ReferenceEquals($Lease.stream,$ExpectedStream) -or
        !$ExpectedStream.CanRead -or !$ExpectedStream.CanWrite -or !$ExpectedStream.CanSeek -or
        ![string]::Equals($ExpectedStream.Name,$AnchorPath,[StringComparison]::Ordinal) -or
        $Lease.settled -isnot [bool] -or $Lease.settled){
        throw 'R1_LEASE_NOT_HELD'
    }
    $map=@{lane='lane';anchor='anchor_id';boot='boot_binding';attempt='attempt'}
    foreach($key in $map.Keys){
        $value=$Lease.($map[$key])
        if($value -isnot [string] -or ![string]::Equals($value,$Scope[$key],[StringComparison]::Ordinal)){
            throw 'R1_LEASE_SCOPE_MISMATCH'
        }
    }
    $cursor=$ExpectedStream.Position
    try{
        $state=Read-W07SlotJournal $ExpectedStream $Scope['anchor']
        if($null -eq $state.active -or
           ![string]::Equals($state.active.lane,$Scope['lane'],[StringComparison]::Ordinal) -or
           ![string]::Equals($state.active.boot_binding,$Scope['boot'],[StringComparison]::Ordinal) -or
           ![string]::Equals($state.active.attempt,$Scope['attempt'],[StringComparison]::Ordinal)){
            throw 'R1_JOURNAL_SCOPE_MISMATCH'
        }
    } finally {
        $ExpectedStream.Position=$cursor
    }
}
