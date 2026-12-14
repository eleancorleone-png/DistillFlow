# Disposable R1 interoperability exercise. No live slot path or provider input.
[CmdletBinding()]
param([switch]$PortableFixture)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if(!($IsWindows -or $IsLinux) -or $IsWindows -eq [bool]$PortableFixture){
    throw 'Use native Windows, or Linux with -PortableFixture'
}
$r1=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../.handoff/checkpoints/DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1/Shared-CaptureSlot.ps1')).Path
. $r1
. (Join-Path $PSScriptRoot 'Shared-W07LaneLease.ps1')
$dir=(New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ('DF-W07-Inert-'+[guid]::NewGuid().ToString('N')))).FullName
$slot=Join-Path $dir 'w07-etw.slot'
$anchor='1'*32
$boot='2'*32
$lanes=@('Q02','Q03_FILE','Q03_RT')
$attempts=@(('3'*32),('4'*32),('5'*32))
# Match only the Unix mapping of a .NET FileShare.None conflict. Do not
# substitute a general "caught exception" for evidence of exclusion.
if($PortableFixture){
    function Open-W07SlotAnchor([string]$Anchor){
        if($Anchor -cne $slot){throw 'OUTSIDE_FIXTURE'}
        [IO.FileStream]::new($Anchor,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None,4096,[IO.FileOptions]::WriteThrough)
    }
}
function Test-Contenders {
    # One fresh child per holder; exercise all three R1 entry points while
    # the parent's exact lease is open. No sleeps or probabilistic race.
    $job=Start-Job -ArgumentList $r1,$slot,$anchor,$boot -ScriptBlock {
        param($modulePath,$slot,$id,$boot)
        $ErrorActionPreference='Stop'
        . $modulePath
        if($IsLinux){
            function Open-W07SlotAnchor([string]$Anchor){
                if($Anchor -cne $slot){throw 'OUTSIDE_FIXTURE'}
                [IO.FileStream]::new($Anchor,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None,4096,[IO.FileOptions]::WriteThrough)
            }
        }
        $blocked=0
        foreach($other in @('Q02','Q03_FILE','Q03_RT')){
            $extra=$null
            try{
                $extra=Enter-W07CaptureSlot $slot $id $other $boot ('6'*32)
                throw 'CONTENDER_OBTAINED_SLOT'
            }catch{
                if($_.Exception.Message -cne 'SLOT_BUSY' -and
                   !($IsLinux -and $_.Exception.GetBaseException() -is [IO.IOException] -and
                    ($_.Exception.GetBaseException().HResult -band 0xffff) -eq 11)){throw}
                $blocked++
            }finally{if($null -ne $extra){Exit-W07CaptureSlot $extra}}
        }
        [pscustomobject]@{worker=$PID;blocked=$blocked}
    }
    try{
        $null=Wait-Job $job -Timeout 16
        if($job.State -ne 'Completed'){throw 'CONTENDER_NOT_COMPLETED'}
        $rows=@(Receive-Job $job -ErrorAction Stop)
        if($rows.Count -ne 1 -or $rows[0].worker -eq $PID -or $rows[0].blocked -ne 3){
            throw 'CONTENDER_COVERAGE_INCOMPLETE'
        }
        return $rows[0].blocked
    }finally{Remove-Job $job -Force}
}
function Assert-Refused([scriptblock]$Check,[string]$Reason) {
    try{& $Check;throw 'EXPECTED_REFUSAL'}
    catch{if($_.Exception.Message -cne $Reason){throw}}
}
$blocked=0
$wrongLane=0
$stale=0
$settled=0
try{
    [IO.File]::WriteAllText($slot,('DF-W07-LOCAL-SLOT-V1 '+$anchor+[char]10),[Text.Encoding]::ASCII)
    for($i=0;$i -lt $lanes.Count;$i++){
        $lane=$lanes[$i]
        $attempt=$attempts[$i]
        $scope=@{lane=$lane;anchor=$anchor;boot=$boot;attempt=$attempt}
        $lease=Enter-W07CaptureSlot $slot $anchor $lane $boot $attempt
        $argsHeld=@{Lease=$lease;ExpectedStream=$lease.stream;AnchorPath=$slot}
        try{
            $lease.stream.Position=3
            Assert-W07LaneLease @argsHeld -Scope $scope
            if($lease.stream.Position -ne 3){throw 'READER_MOVED_CURSOR'}
            $blocked+=Test-Contenders
            foreach($other in $lanes){
                if($lane -ceq $other){continue}
                $wrong=$scope.Clone();$wrong.lane=$other
                Assert-Refused {Assert-W07LaneLease @argsHeld -Scope $wrong} 'R1_LEASE_SCOPE_MISMATCH'
                $wrongLane++
            }
            foreach($field in @('boot','attempt','anchor')){
                $wrong=$scope.Clone();$wrong[$field]='8'*32
                Assert-Refused {Assert-W07LaneLease @argsHeld -Scope $wrong} 'R1_LEASE_SCOPE_MISMATCH'
                $stale++
            }
            # Even matching metadata on both sides cannot replace the
            # durable readback of a different attempt.
            $lease.attempt='9'*32
            $wrong=$scope.Clone();$wrong.attempt=$lease.attempt
            Assert-Refused {Assert-W07LaneLease @argsHeld -Scope $wrong} 'R1_JOURNAL_SCOPE_MISMATCH'
            $lease.attempt=$attempt
            Assert-W07LaneLease @argsHeld -Scope $scope
            if($i -lt 2){
                # Synthetic only: advance this disposable journal across
                # all three lanes; this is not the parked successor route.
                Complete-W07CaptureSlot $lease {
                    param($held,$test)
                    $test.synthetic -eq $true -and $held.attempt -ceq $test.attempt
                } @{synthetic=$true;attempt=$attempt}
                Assert-Refused {Assert-W07LaneLease @argsHeld -Scope $scope} 'R1_LEASE_NOT_HELD'
                $settled++
            }
        }finally{Exit-W07CaptureSlot $lease}
        Assert-Refused {Assert-W07LaneLease @argsHeld -Scope $scope} 'R1_LEASE_NOT_HELD'
        if($i -lt 2){
            Assert-Refused {Enter-W07CaptureSlot $slot $anchor $lanes[$i+1] $boot $attempt} 'ATTEMPT_REPLAY'
        }
    }
    $before=(Get-FileHash -LiteralPath $slot).Hash
    foreach($lane in $lanes){
        Assert-Refused {Enter-W07CaptureSlot $slot $anchor $lane ('7'*32) ('6'*32)} 'PREVIOUS_ATTEMPT_UNRESOLVED'
    }
    if((Get-FileHash -LiteralPath $slot).Hash -cne $before){throw 'HOLD_CHANGED'}
    if($blocked -ne 9 -or $wrongLane -ne 6 -or $stale -ne 9 -or $settled -ne 2){throw 'INCOMPLETE_SHARED_MATRIX'}
    $result=[ordered]@{fixture_only=$true;lanes=3;cross_process_busy=$blocked;wrong_lane=$wrongLane;
        stale_scope=$stale;synthetic_settlements=$settled;unresolved_held_preserved=$true;
        etw_started=$false;real_slot_touched=$false;acceptance=$false}
}finally{Remove-Item -LiteralPath $dir -Recurse -Force}
$result | ConvertTo-Json -Compress
