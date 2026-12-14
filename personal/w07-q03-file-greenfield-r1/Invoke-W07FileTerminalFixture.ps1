# Tests only. No live path or provider can be supplied.
[CmdletBinding()]
param([switch]$PortableFixture,[switch]$OuterLeaseFixture)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if ($IsWindows -eq [bool]$PortableFixture) { throw 'Select native Windows or explicitly pass -PortableFixture on Linux' }
if (!$IsWindows -and !$IsLinux) { throw 'Only Windows and Linux fixtures supported' }

. (Join-Path $PSScriptRoot '../../.handoff/checkpoints/DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1/Shared-CaptureSlot.ps1')
. (Join-Path $PSScriptRoot 'Get-W07SuccessorParkedAdmission.ps1')
. (Join-Path $PSScriptRoot 'Invoke-W07FileWithBrokerLease.ps1')
$originalProfile=$env:USERPROFILE
$fixtureProfile=(New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ('DF-W07-TerminalFixture-'+[guid]::NewGuid().ToString('N')))).FullName
try {
    $env:USERPROFILE=$fixtureProfile
    if ($PortableFixture) {
        # Substitute only the platform-specific opener in this isolated test.
        # The real parked checks, slot reader, HELD writer and Complete remain.
        function Open-W07SlotAnchor {
            param([Parameter(Mandatory)][string]$Anchor)
            $full=[IO.Path]::GetFullPath($Anchor)
            if (!$full.StartsWith($fixtureProfile + [IO.Path]::DirectorySeparatorChar,[StringComparison]::Ordinal) -or
                [IO.Path]::GetFileName($full) -cne 'w07-etw.slot') { throw 'OUTSIDE_FIXTURE_ROOT' }
            [IO.FileStream]::new($full,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None,4096,[IO.FileOptions]::WriteThrough)
        }
    }
    if ($OuterLeaseFixture) {
        & (Join-Path $PSScriptRoot 'Test-W07FileWithBrokerLease.ps1')
    } else {
        & (Join-Path $PSScriptRoot 'Test-W07FileTerminalSettlement.ps1')
    }
} finally {
    $env:USERPROFILE=$originalProfile
    Remove-Item -LiteralPath $fixtureProfile -Recurse -Force
}
