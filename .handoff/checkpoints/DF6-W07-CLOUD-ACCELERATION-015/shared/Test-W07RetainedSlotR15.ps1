# Disposable synthetic journal used only to check compatibility with R1.
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if(!$IsWindows -and !$IsLinux){throw 'UNSUPPORTED_FIXTURE_HOST'}
. (Join-Path $PSScriptRoot '../../DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1/Shared-CaptureSlot.ps1')
. (Join-Path $PSScriptRoot 'Read-W07RetainedSlotR15.ps1')
$root=(New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ('DFW07R15-'+[guid]::NewGuid().ToString('N')))).FullName
$slot=Join-Path $root 'w07-etw.slot'
$anchor='1'*32
$boot='2'*32
$old='3'*32
$new='4'*32
$proposed='5'*32
$previous='6'*32
if($IsLinux){
    function Open-W07SlotAnchor([string]$Anchor) {
        if($Anchor -cne $slot){throw 'OUTSIDE_FIXTURE'}
        [IO.FileStream]::new($Anchor,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None,4096,[IO.FileOptions]::WriteThrough)
    }
}
function Pin { (Get-FileHash -LiteralPath $slot -Algorithm SHA256).Hash.ToLowerInvariant() }
function Check-R15([string]$Lane,[string]$Prior,[string]$Proposed,[string]$Want,[string]$Digest=(Pin),[string]$BootOverride=$boot) {
    $stream=[IO.File]::Open($slot,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
    $cursor=[Math]::Min($stream.Length,7L);$stream.Position=$cursor
    $fields=@{Stream=$stream; ExpectedAnchor=$anchor; ExpectedSnapshotSha256=$Digest; PriorLane=$Lane;
              PriorBoot=$BootOverride; PriorAttempt=$Prior; ProposedAttempt=$Proposed}
    try{
        $x=Read-W07RetainedSlotR15 @fields
        if($x.status -cne $Want -or !$x.review_only -or $x.capture_permitted -or $x.retry -or $x.accepted){
            throw ('UNEXPECTED_'+$x.status)
        }
    }catch{
        if($_.Exception.Message -cne $Want){throw}
    }finally{
        $preserved=$stream.Position -eq $cursor
        $stream.Dispose()
        if(!$preserved){throw 'CURSOR_CHANGED'}
    }
}
function Close-FixtureAttempt([string]$Lane,[string]$Attempt) {
    $l=Enter-W07CaptureSlot $slot $anchor $Lane $boot $Attempt
    try{Complete-W07CaptureSlot -Lease $l -VerifyTerminal {return $true} -Evidence $Attempt}
    finally{Exit-W07CaptureSlot $l}
}
try {
    [IO.File]::WriteAllText($slot,('DF-W07-LOCAL-SLOT-V1 '+$anchor+[char]10),[Text.Encoding]::ASCII)
    Check-R15 Q02 $old $proposed 'HOLD_PRIOR_NOT_LAST_SETTLED'
    Close-FixtureAttempt Q02 $old
    $first=Pin
    Check-R15 Q02 $old $new 'REVIEW_PRIOR_SETTLED'
    Check-R15 Q02 $old $old 'HOLD_PROPOSED_ATTEMPT_USED'
    if((Pin) -cne $first){throw 'AUDIT_CHANGED_FIRST'}
    Close-FixtureAttempt Q03_FILE $new
    Check-R15 Q02 $old $proposed 'R15_SNAPSHOT_MISMATCH' $first
    Check-R15 Q02 $old $proposed 'HOLD_PRIOR_NOT_LAST_SETTLED'
    Check-R15 Q03_FILE $new $proposed 'REVIEW_PRIOR_SETTLED'
    Check-R15 Q03_FILE $new $proposed 'HOLD_PRIOR_NOT_LAST_SETTLED' (Pin) $previous
    # A byte-altered copy (with its own exact SHA) cannot be interpreted as
    # equivalent by the legacy parser's culture-aware comparisons.
    $canonical=[IO.File]::ReadAllText($slot)
    $changed=$canonical.Replace('HELD Q02',('HELD'+[char]0+' Q02'))
    $copy=Join-Path $root 'disposable-copy.slot'
    [IO.File]::WriteAllText($copy,$changed,[Text.Encoding]::ASCII)
    $saved=$slot
    $slot=$copy
    try{Check-R15 Q03_FILE $new $proposed 'R15_NONCANONICAL_JOURNAL_BYTES'}
    finally{$slot=$saved}
    $next=Enter-W07CaptureSlot $slot $anchor Q03_RT $boot $proposed
    Exit-W07CaptureSlot $next # preserve HELD; do not settle or retry.
    $held=Pin
    Check-R15 Q03_FILE $new $previous 'HOLD_ACTIVE'
    if((Pin) -cne $held){throw 'AUDIT_CHANGED_HOLD'}
    # A pinned corrupt/torn journal still cannot bypass the existing parser.
    [IO.File]::AppendAllText($slot,'SETTLED Q03_RT',[Text.Encoding]::ASCII)
    Check-R15 Q03_FILE $new $previous 'JOURNAL_TORN'
    [pscustomobject]@{scope='synthetic_only';platform=if($IsWindows){'win32'}else{'linux'};passed=10;
        candidate='r15_retained_slot_no_effect';old_slot_touched=$false;capture_permitted=$false;accepted=$false} |
        ConvertTo-Json -Compress
}finally{
    Remove-Item -LiteralPath $root -Recurse -Force
}
