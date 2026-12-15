Set-StrictMode -Version Latest

# Reads a broker-retained stream against external pins. Caller owns exclusion
# and disposal. Never opens, enters, settles, authorizes or activates a slot.
function Read-W07RetainedSlotR15 {
    [CmdletBinding()]
    param([Parameter(Mandatory)][IO.FileStream]$Stream,
          [Parameter(Mandatory)][string]$ExpectedAnchor,
          [Parameter(Mandatory)][string]$ExpectedSnapshotSha256,
          [Parameter(Mandatory)][string]$PriorLane,
          [Parameter(Mandatory)][string]$PriorBoot,
          [Parameter(Mandatory)][string]$PriorAttempt,
          [Parameter(Mandatory)][string]$ProposedAttempt)
    $ErrorActionPreference='Stop'
    foreach($s in @($ExpectedAnchor,$PriorBoot,$PriorAttempt,$ProposedAttempt)) {
        if($s -cnotmatch '\A[a-f0-9]{32}\z'){throw 'R15_INVALID_BINDING'}
    }
    if($PriorLane -cnotmatch '\A(?:Q02|Q03_FILE|Q03_RT)\z' -or
       $ExpectedSnapshotSha256 -cnotmatch '\A[a-f0-9]{64}\z' -or
       $ExpectedSnapshotSha256 -cmatch '\A0+\z' -or !$Stream.CanRead -or !$Stream.CanSeek){
        throw 'R15_INVALID_BINDING'
    }
    $cursor=$Stream.Position
    try {
        $length=$Stream.Length
        if($length -lt 1 -or $length -gt 1048576){throw 'R15_JOURNAL_BOUND'}
        $bytes=[byte[]]::new([int]$length)
        $Stream.Position=0
        $Stream.ReadExactly($bytes,0,$bytes.Length)
        $hash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)).ToLowerInvariant()
        if($hash -cne $ExpectedSnapshotSha256){throw 'R15_SNAPSHOT_MISMATCH'}
        # Reject alternate bytes before R1's culture-aware operator comparisons.
        $text=[Text.UTF8Encoding]::new($false,$true).GetString($bytes)
        if($text -cmatch '[^\x0a\x20\x2d\x30-\x39\x41-\x5a\x5f\x61-\x7a]'){
            throw 'R15_NONCANONICAL_JOURNAL_BYTES'
        }
        $lines=$text.Split([char]10)
        for($i=1;$i -lt $lines.Length-1;++$i){
            if($lines[$i] -cnotmatch '\A(?:HELD|SETTLED) (?:Q02|Q03_FILE|Q03_RT) [a-f0-9]{32} [a-f0-9]{32}\z'){
                throw 'R15_NONCANONICAL_JOURNAL_BYTES'
            }
        }
        $parsed=Read-W07SlotJournal $Stream $ExpectedAnchor
        if($Stream.Length -ne $length){throw 'R15_SNAPSHOT_DRIFT'}
        $Stream.Position=0
        $Stream.ReadExactly($bytes,0,$bytes.Length)
        if($Stream.Length -ne $length -or
           [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)).ToLowerInvariant() -cne $hash){
            throw 'R15_SNAPSHOT_DRIFT'
        }
        $status='REVIEW_PRIOR_SETTLED'
        if($null -ne $parsed.active) {
            $status='HOLD_ACTIVE'
        } elseif($parsed.used.Contains($ProposedAttempt)) {
            $status='HOLD_PROPOSED_ATTEMPT_USED'
        } else {
            $tail=([char]10).ToString()+'SETTLED '+$PriorLane+' '+$PriorBoot+' '+$PriorAttempt+[char]10
            if(!$text.EndsWith($tail,[StringComparison]::Ordinal)){$status='HOLD_PRIOR_NOT_LAST_SETTLED'}
        }
        return [pscustomobject]@{
            status=$status;snapshot_sha256=$hash;review_only=$true
            capture_permitted=$false;retry=$false;accepted=$false
        }
    } finally {
        $Stream.Position=$cursor
    }
}
