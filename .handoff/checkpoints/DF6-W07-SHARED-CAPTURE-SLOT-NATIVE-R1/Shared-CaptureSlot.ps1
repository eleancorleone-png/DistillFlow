Set-StrictMode -Version Latest

# Local cooperative project interlock. Not an ETW authority or independent ledger.
# Provision the one anchor explicitly; normal callers never initialize or truncate it.
function Open-W07SlotAnchor {
    param([Parameter(Mandatory)][string]$Anchor)
    if ($Anchor -notmatch '^[A-Za-z]:\\[A-Za-z0-9_. -]+(?:\\[A-Za-z0-9_. -]+)*\\w07-etw\.slot$' -or
        $Anchor -match '\\(?:\.|\.\.)(?:\\|$)') { throw 'INVALID_ANCHOR_PATH' }
    $item=Get-Item -LiteralPath $Anchor -Force -ErrorAction Stop
    if($item.FullName -ine $Anchor -or $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'INVALID_ANCHOR'}
    for($dir=$item.Directory;$null -ne $dir;$dir=$dir.Parent){
        if($dir.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'REPARSE_ANCESTOR'}
    }
    try {
        return [IO.FileStream]::new($Anchor,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None,4096,[IO.FileOptions]::WriteThrough)
    } catch [IO.IOException] {
        if(($_.Exception.HResult -band 0xffff) -in @(32,33)){throw 'SLOT_BUSY'}
        throw
    }
}

function Read-W07SlotJournal {
    param([IO.FileStream]$Stream,[string]$ExpectedAnchorId)
    if($ExpectedAnchorId -cnotmatch '^[a-f0-9]{32}$' -or $Stream.Length -lt 1 -or $Stream.Length -gt 1048576){throw 'JOURNAL_HOLD'}
    $bytes=[byte[]]::new([int]$Stream.Length)
    $Stream.Position=0;$offset=0
    while($offset -lt $bytes.Length){
        $n=$Stream.Read($bytes,$offset,$bytes.Length-$offset)
        if($n -le 0){throw 'JOURNAL_SHORT_READ'}
        $offset+=$n
    }
    $body=[Text.UTF8Encoding]::new($false,$true).GetString($bytes)
    if(!$body.EndsWith([string][char]10) -or $body.Contains([char]13)){throw 'JOURNAL_TORN'}
    $lines=$body.Substring(0,$body.Length-1).Split([char]10)
    if($lines[0] -cne ('DF-W07-LOCAL-SLOT-V1 '+$ExpectedAnchorId)){throw 'ANCHOR_ID_MISMATCH'}
    $active=$null
    $used=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    for($i=1;$i -lt $lines.Count;++$i){
        $f=$lines[$i].Split(' ')
        if($f.Count -ne 4 -or $f[1] -cnotin @('Q02','Q03_FILE','Q03_RT') -or
            $f[2] -cnotmatch '^[a-f0-9]{32}$' -or $f[3] -cnotmatch '^[a-f0-9]{32}$'){throw 'JOURNAL_CORRUPT'}
        if($f[0] -ceq 'HELD'){
            if($null -ne $active -or !$used.Add($f[3])){throw 'JOURNAL_SEQUENCE_INVALID'}
            $active=[pscustomobject]@{lane=$f[1];boot_binding=$f[2];attempt=$f[3]}
        }elseif($f[0] -ceq 'SETTLED'){
            if($null -eq $active -or $active.lane -cne $f[1] -or $active.boot_binding -cne $f[2] -or $active.attempt -cne $f[3]){
                throw 'JOURNAL_RELEASE_MISMATCH'
            }
            $active=$null
        }else{throw 'JOURNAL_RECORD_NOT_RECOGNIZED'}
    }
    return [pscustomobject]@{active=$active;used=$used}
}

function Add-W07SlotJournalLine {
    param([IO.FileStream]$Stream,[string]$Line)
    $bytes=[Text.Encoding]::ASCII.GetBytes($Line+[char]10)
    if($Stream.Length+$bytes.Length -gt 1048576){throw 'JOURNAL_FULL'}
    $Stream.Position=$Stream.Length
    $Stream.Write($bytes,0,$bytes.Length)
    $Stream.Flush($true)
}

function Enter-W07CaptureSlot {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Anchor,[Parameter(Mandatory)][string]$ExpectedAnchorId,
        [Parameter(Mandatory)][ValidateSet('Q02','Q03_FILE','Q03_RT')][string]$Lane,
        [Parameter(Mandatory)][string]$BootBinding,[Parameter(Mandatory)][string]$Attempt)
    if($Lane -cnotin @('Q02','Q03_FILE','Q03_RT') -or $BootBinding -cnotmatch '^[a-f0-9]{32}$' -or $Attempt -cnotmatch '^[a-f0-9]{32}$'){
        throw 'INVALID_BINDING'
    }
    $fs=Open-W07SlotAnchor $Anchor
    $keep=$false
    try{
        $state=Read-W07SlotJournal $fs $ExpectedAnchorId
        if($null -ne $state.active){throw 'PREVIOUS_ATTEMPT_UNRESOLVED'}
        if($state.used.Contains($Attempt)){throw 'ATTEMPT_REPLAY'}
        Add-W07SlotJournalLine $fs ('HELD '+$Lane+' '+$BootBinding+' '+$Attempt)
        $proof=Read-W07SlotJournal $fs $ExpectedAnchorId
        if($null -eq $proof.active -or $proof.active.attempt -cne $Attempt -or
            $proof.active.boot_binding -cne $BootBinding -or $proof.active.lane -cne $Lane){throw 'RESERVATION_READBACK_FAILED'}
        $keep=$true
        return [pscustomobject]@{stream=$fs;lane=$Lane;boot_binding=$BootBinding;attempt=$Attempt;anchor_id=$ExpectedAnchorId;settled=$false}
    }finally{if(!$keep){$fs.Dispose()}}
}

# The caller supplies a lane-specific trusted terminal verifier, not a boolean.
# No verifier for real Q02/FILE/RT is configured by this module.
# Throws and a dropped process leave HELD durable. No automatic recovery or replay.
function Complete-W07CaptureSlot {
    [CmdletBinding()]
    param([Parameter(Mandatory)]$Lease,[Parameter(Mandatory)][scriptblock]$VerifyTerminal,
      [Parameter(Mandatory)]$Evidence)
    if($Lease.settled -or !$Lease.stream.CanWrite){throw 'LEASE_NOT_HELD'}
    $check=@(& $VerifyTerminal $Lease $Evidence)
    if($check.Count -ne 1 -or $check[0] -isnot [bool] -or !$check[0]){throw 'TERMINAL_UNVERIFIED'}
    $state=Read-W07SlotJournal $Lease.stream $Lease.anchor_id
    if($null -eq $state.active -or $state.active.lane -cne $Lease.lane -or
        $state.active.boot_binding -cne $Lease.boot_binding -or $state.active.attempt -cne $Lease.attempt){
        throw 'LEASE_READBACK_MISMATCH'
    }
    Add-W07SlotJournalLine $Lease.stream ('SETTLED '+$Lease.lane+' '+$Lease.boot_binding+' '+$Lease.attempt)
    $after=Read-W07SlotJournal $Lease.stream $Lease.anchor_id
    if($null -ne $after.active -or !$after.used.Contains($Lease.attempt)){throw 'SETTLEMENT_READBACK_FAILED'}
    $Lease.settled=$true
}

function Exit-W07CaptureSlot {
    param([Parameter(Mandatory)]$Lease)
    # Disposal never clears a durable HELD entry.
    $Lease.stream.Dispose()
}
