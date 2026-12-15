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

# Shape vetoes only. FILE retains its original flattened broker scope.
# Q02/RT use the existing interlock.cjs terminal binding, plus the R1
# anchor/attempt and proof references. Neither the shape nor a local
# diagnostic replaces a commissioned, lane-specific terminal verifier.
function Assert-W07HeldTerminal {
    param([Collections.IDictionary]$Scope,[Collections.IDictionary]$Evidence,
          [Collections.IDictionary]$OriginalPins)
    $ErrorActionPreference='Stop'
    $file=$Scope['lane'] -ceq 'Q03_FILE'
    $bound=@('host','boot','lane','lease','generation')
    if(!$file -and $Evidence['binding'] -isnot [Collections.IDictionary]){
        throw 'TERMINAL_SCOPE_MISMATCH'
    }
    foreach($k in $Scope.Keys){
        $src=$Evidence
        if(!$file -and $k -cin $bound){$src=$Evidence['binding']}
        if($src[$k] -isnot [string] -or
           ![string]::Equals($src[$k],$Scope[$k],[StringComparison]::Ordinal)){
            throw 'TERMINAL_SCOPE_MISMATCH'
        }
    }
    if(!$file){
        foreach($k in @('original_controller','independent_reader','protected_readback',
                         'controller_is_reader','original_effect_unknown')){
            if($Evidence[$k] -isnot [bool] -or
               $Evidence[$k] -ne ($k -cnotin @('controller_is_reader','original_effect_unknown'))){
                throw 'TERMINAL_UNVERIFIED'
            }
        }
        $drain=if($Scope['lane'] -ceq 'Q03_RT'){'natural'}else{'not_applicable'}
        foreach($pair in @(@('kind','terminal'),@('stop_semantics','confirmed_same_generation'),@('drain',$drain))){
            $v=$Evidence[$pair[0]]
            if($v -isnot [string] -or ![string]::Equals($v,$pair[1],[StringComparison]::Ordinal)){
                throw 'TERMINAL_UNVERIFIED'
            }
        }
    }
    foreach($k in @('terminal_proof','protected_original_readback')){
        $pin=$Evidence[$k]
        if($pin -isnot [string] -or $pin -cnotmatch '\A[a-fA-F0-9]{64}\z' -or $pin -match '\A0+\z'){
            throw 'TERMINAL_OR_READBACK_PIN_MISSING'
        }
        if($null -ne $OriginalPins -and ![string]::Equals($pin,$OriginalPins[$k],[StringComparison]::Ordinal)){
            throw 'TERMINAL_PIN_CHANGED'
        }
    }
}

# Separate candidate route. The pinned borrower supplies an internal immutable
# outcome, NOT the diagnostic JSON or a translated exit. Preserve the existing
# cleanup veto even when a controller required neither policy nor SACL changes.
function Get-W07PositiveCarrier {
    param([AllowEmptyCollection()][AllowNull()][object[]]$Rows)
    if($null -eq $Rows -or $Rows.Count -ne 1 -or
       $Rows[0] -isnot [Collections.Specialized.OrderedDictionary] -or
       !$Rows[0].IsReadOnly -or $Rows[0].Count -ne 5){throw 'FILE_POSITIVE_CARRIER_INVALID'}
    $o=$Rows[0]
    foreach($name in $o.Keys){
        if($name -isnot [string] -or $name -cnotmatch '\A(?:status|audit_restored|sacl_restored|qualification|carrier)\z'){
            throw 'FILE_POSITIVE_CARRIER_INVALID'
        }
    }
    if($o['status'] -isnot [string] -or
       ![string]::Equals($o['status'],'POSITIVE_CANDIDATE_ONLY',[StringComparison]::Ordinal) -or
       $o['audit_restored'] -isnot [bool] -or !$o['audit_restored'] -or
       $o['sacl_restored'] -isnot [bool] -or !$o['sacl_restored'] -or
       $o['qualification'] -isnot [bool] -or $o['qualification'] -or
       $o['carrier'] -isnot [string] -or
       $o['carrier'] -cnotmatch '\ADF\.W07\.Q03\.FILE\.POSITIVE\.R15:(?!00000000)[0-9a-f]{8}(?:(?!0{64})[0-9a-f]{64}){8}\z'){
        throw 'FILE_POSITIVE_CARRIER_INVALID'
    }
    return $o['carrier']
}

# Broker internal. No open, reservation, authority acquisition or disposal.
# The owner must supply its exact R1 lease/stream and a frozen admission
# scope. The owner retains disposal; failure leaves durable HELD. This is
# not a route from PARKED. No Q02 or RT production callback is installed.
function Invoke-W07RetainedLane {
    [CmdletBinding()]
    param([Parameter(Mandatory)]$Lease,
          [Parameter(Mandatory)][Collections.IDictionary]$Scope,
          [Parameter(Mandatory)][string]$AnchorPath,
          [Parameter(Mandatory)][IO.FileStream]$ExpectedStream,
          [Parameter(Mandatory)][scriptblock]$InvokeBorrower,
          [Parameter(Mandatory)][scriptblock]$ReadIndependentTerminal,
          [Parameter(Mandatory)][scriptblock]$VerifyProtectedSameRunTerminal,
          [ValidateNotNull()][scriptblock]$VerifyPositiveHandoff)
    $ErrorActionPreference='Stop'
    # Mode is selected at protected composition, never inferred from writer output.
    $positive=$PSBoundParameters.ContainsKey('VerifyPositiveHandoff')
    if($positive -and $Scope['lane'] -cne 'Q03_FILE'){throw 'R1_WRONG_POSITIVE_LANE'}
    if(!$Scope.IsReadOnly){throw 'R1_MUTABLE_SCOPE'}
    $file=$Scope['lane'] -ceq 'Q03_FILE'
    if(!$file){
        # AsReadOnly() alone is a view. Unlike FILE's broker-local map,
        # a borrowed scope can still have an alias to its mutable backing.
        $frozenValues=[ordered]@{}
        foreach($k in $Scope.Keys){
            if($k -isnot [string] -or $Scope[$k] -isnot [string]){throw 'R1_INCOMPLETE_SCOPE'}
            $frozenValues.Add($k,$Scope[$k])
        }
        $Scope=$frozenValues.AsReadOnly()
    }
    $binding=@{Scope=$Scope;AnchorPath=$AnchorPath;ExpectedStream=$ExpectedStream}
    Assert-W07LaneLease -Lease $Lease @binding
    $required=if($file){
        @('history','route_digest','candidate_ticket','image_digest','coordination_window')
    }else{@('host','lease','generation')}
    foreach($k in $required){
        if($Scope[$k] -isnot [string] -or
           ($file -and $Scope[$k] -cnotmatch '\A[a-fA-F0-9]{64}\z') -or
           (!$file -and $Scope[$k] -cnotmatch '\A[A-Za-z0-9_.:-]{1,80}\z')){
            throw 'R1_INCOMPLETE_SCOPE'
        }
    }
    # A borrower may not be re-entered on the same lease after uncertainty.
    if($null -ne $Lease.PSObject.Properties['W07Borrowed']){throw 'R1_ALREADY_BORROWED'}
    $Lease | Add-Member -NotePropertyName W07Borrowed -NotePropertyValue $true
    $writer=@(& $InvokeBorrower $Lease)
    Assert-W07LaneLease -Lease $Lease @binding
    if($positive){
        $carrier=Get-W07PositiveCarrier -Rows $writer
    }elseif($file){
        Assert-W07R3WriterReturned -Rows $writer
    }elseif($writer.Count -ne 0){
        # Q02/RT adapters must throw on uncertainty and return no pipeline
        # output. Never reinterpret a diagnostic or a local HOLD as success.
        throw 'R1_BORROWER_DIAGNOSTIC_HOLD'
    }
    $terminal=@(& $ReadIndependentTerminal $Scope)
    if($terminal.Count -ne 1 -or $terminal[0] -isnot [Collections.IDictionary]){
        throw 'INDEPENDENT_TERMINAL_UNAVAILABLE'
    }
    $e=$terminal[0]
    Assert-W07HeldTerminal -Scope $Scope -Evidence $e
    if($file){$fileFrame=Get-W07FileAssemblyFrame -Scope $Scope -Evidence $e}
    if($positive){
        # Seven R3/E2 pins (including the signed returned-control digest)
        # must match before a separately commissioned verifier can inspect
        # the raw loss, current E1 cut and retained holder attestation.
        if(!$fileFrame.Substring($fileFrame.Length-576,448).Equals(
               $carrier.Substring($carrier.Length-448),[StringComparison]::Ordinal)){
            throw 'FILE_POSITIVE_ASSEMBLY_MISMATCH'
        }
    }
    $pins=@{terminal_proof=$e['terminal_proof'];protected_original_readback=$e['protected_original_readback']}
    Assert-W07LaneLease -Lease $Lease @binding
    Complete-W07CaptureSlot -Lease $Lease -VerifyTerminal {
        param($retained,$evidence)
        if($positive){
            $veto=@(& $VerifyPositiveHandoff $Scope $carrier)
            if($veto.Count -ne 1 -or $veto[0] -isnot [bool] -or !$veto[0]){return $false}
            Assert-W07LaneLease -Lease $retained @binding
            Assert-W07HeldTerminal -Scope $Scope -Evidence $evidence -OriginalPins $pins
            $null=Get-W07FileAssemblyFrame -Scope $Scope -Evidence $evidence -Prior $fileFrame
        }
        $reply=@(& $VerifyProtectedSameRunTerminal $retained $evidence)
        Assert-W07LaneLease -Lease $retained @binding
        Assert-W07HeldTerminal -Scope $Scope -Evidence $evidence -OriginalPins $pins
        if($file){$null=Get-W07FileAssemblyFrame -Scope $Scope -Evidence $evidence -Prior $fileFrame}
        if($reply.Count -ne 1 -or $reply[0] -isnot [bool]){return $false}
        return $reply[0]
    } -Evidence $e
    [pscustomobject]@{terminal_disposition='SETTLED_BY_VERIFIED_TERMINAL';writer_result=$writer;acceptance=$false}
}
