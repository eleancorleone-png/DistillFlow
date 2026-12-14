param(
    [Parameter(Mandatory)][string]$PinnedRepoCheckout,
    [Parameter(Mandatory)][string]$ExactObserverHeader,
    [Parameter(Mandatory)][string]$ExactObserverObject,
    [Parameter(Mandatory)][string]$ExactKeeperObject,
    [Parameter(Mandatory)][string]$ExactCarrierObject,
    [Parameter(Mandatory)][string]$NewBuildDirectory
)
$ErrorActionPreference = 'Stop'
$base = '4fda820f9165ed26b3679da589ddba0729720289'
function Assert-Pin([string]$File,[string]$Digest) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $File).Hash.ToLowerInvariant() -ne $Digest) {
        throw "Unexpected build input bytes: $File"
    }
}
if($env:VSCMD_ARG_TGT_ARCH -ne 'x64' -or $env:WindowsSDKVersion.TrimEnd('\') -ne '10.0.22621.0' -or
   $env:VCToolsVersion.TrimEnd('\') -ne '14.44.35207') {
    throw 'Use the approved x64 MSVC 14.44.35207 / Windows SDK 10.0.22621.0 developer environment.'
}
Assert-Pin $ExactObserverHeader 'ed9b149326e0ba6d79fc1e6e0e4371ab495d5eb03694bf8d923932eaa7180301'
Assert-Pin $ExactObserverObject 'dcf858e85f88070882f6506ecb95b4724430a63fefd51394d74a6fce9bb0bf36'
Assert-Pin $ExactKeeperObject '426dcea024a130c66cffc36db84ace9011e3c90f9ec16ce0fc107686e809c66e'
Assert-Pin $ExactCarrierObject '369ac6213c27a93909088a0e781eddfc1800084abaf9c287a45675f6b8a85bcb'
$layout = [ordered]@{
    'DF6-W07-Q03-FILE-COMMISSION-PREP-R1' = @('e2_sequential_controller_r1.h')
    'DF6-W07-Q03-FILE-CAPTURE-BIND-R1' = @('e2_stop_export_r1.h')
    'DF6-W07-Q03-FILE-ENDPOINT-BIND-R1' = @('observe_with_phase_authority_r1.h','phase_authority_binding_r1.h')
    'DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1' = @('q03_file_held_handoff_r2.h')
    'DF6-W07-Q03-FILE-VERIFY-R2' = @('q03_file_anchored_terminal_reader_r3.h')
    'DF6-W07-BLOCKER-RESOLUTION-001' = @('q03_file_keeper_once_r1.h')
    'DF6-W07-CONTROLLED-PROGRESS-008' = @('q03_file_carrier_008.h')
}
$branchHead=(& git -C $PinnedRepoCheckout rev-parse HEAD)
if($LASTEXITCODE -ne 0 -or $branchHead -ne $base){throw 'Detached exact input commit required'}
foreach($key in $layout.Keys){
    foreach($name in $layout[$key]){
        & git -C $PinnedRepoCheckout diff --quiet $base -- ".handoff/checkpoints/$key/$name"
        if($LASTEXITCODE -ne 0){ throw "Tracked input differs from exact checkout: $key/$name" }
    }
}
if(Test-Path -LiteralPath $NewBuildDirectory){throw 'Require an unused build directory'}
New-Item -ItemType Directory -Path $NewBuildDirectory | Out-Null
$dst=(Resolve-Path -LiteralPath $NewBuildDirectory).Path
foreach($key in $layout.Keys){
    $dir=Join-Path $dst $key
    New-Item -ItemType Directory -Path $dir | Out-Null
    foreach($name in $layout[$key]){
        Copy-Item -LiteralPath (Join-Path $PinnedRepoCheckout ".handoff/checkpoints/$key/$name") -Destination $dir
    }
}
$dir=Join-Path $dst 'DF6-W07-Q03-FILE-SPRINT-R1'
New-Item -ItemType Directory -Path $dir | Out-Null
foreach($n in 'q03_file_composition.cpp','q03_file_composition.h'){
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $n) -Destination $dir
}
Copy-Item -LiteralPath $ExactObserverHeader -Destination (Join-Path $dst 'q03_file_observer.h')
Push-Location -LiteralPath $dst
try {
    $env:CL=$null; $env:_CL_=$null; $env:LINK=$null; $env:_LINK_=$null
    $incKeeper=Join-Path $dst 'DF6-W07-BLOCKER-RESOLUTION-001'
    $incCarrier=Join-Path $dst 'DF6-W07-CONTROLLED-PROGRESS-008'
    & cl.exe /nologo /std:c++17 /EHsc /MD /W4 /WX /c "/I$dst" "/I$incKeeper" "/I$incCarrier" /Foq03-file-composition.obj (Join-Path $dir 'q03_file_composition.cpp')
    if($LASTEXITCODE -ne 0){throw 'Native object build failed; do not substitute binaries'}
    # Distributable callable candidate is a static library; closure proof is the
    # separate unexecuted NOENTRY image, never load it or treat it as a product.
    & lib.exe /nologo /WX /OUT:q03-file-composition-candidate.lib q03-file-composition.obj $ExactKeeperObject $ExactCarrierObject $ExactObserverObject
    if($LASTEXITCODE -ne 0){throw 'Native static library build failed'}
    & link.exe /nologo /WX /DLL /NOENTRY /OPT:NOREF /INCREMENTAL:NO /MACHINE:X64 /OUT:q03-file-closure-link-only.dll q03-file-composition.obj $ExactKeeperObject $ExactCarrierObject $ExactObserverObject kernel32.lib ucrt.lib vcruntime.lib msvcprt.lib advapi32.lib bcrypt.lib
    if($LASTEXITCODE -ne 0){throw 'Native closure link failed'}
    & dumpbin.exe /imports q03-file-closure-link-only.dll
    if($LASTEXITCODE -ne 0){throw 'Could not inspect closure imports'}
    Get-FileHash -Algorithm SHA256 -LiteralPath q03-file-composition.obj,q03-file-composition-candidate.lib,q03-file-closure-link-only.dll
    'compile_link_only=true execution=false capture=false'
} finally { Pop-Location }
