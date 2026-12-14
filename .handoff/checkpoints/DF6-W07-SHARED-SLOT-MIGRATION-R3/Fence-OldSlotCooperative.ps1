$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
function Test-LegacyReadWriteDenied([string]$path) {
 $check=$null
 try{$check=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None);return $false}
 catch [UnauthorizedAccessException]{return (($_.Exception.HResult -band 0xffff) -eq 5)}
 catch [IO.IOException]{return (($_.Exception.HResult -band 0xffff) -eq 5)}
 finally{if($null -ne $check){$check.Dispose()}}
}
$profile=Get-Item -LiteralPath $env:USERPROFILE -Force
if($profile.FullName -notmatch '^[A-Za-z]:\\Users\\[A-Za-z0-9_. -]+$' -or ($profile.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Unexpected profile root'}
$oldRoot=Join-Path $profile.FullName 'DF-W07-ProjectCaptureSlot-V1'
$old=Join-Path $oldRoot 'w07-etw.slot'
$original=Get-Item -LiteralPath $old -Force
if($original.PSIsContainer -or $original.Length -gt 4096 -or ($original.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
    ($original.Directory.Attributes -band [IO.FileAttributes]::ReparsePoint)){throw 'Unexpected old journal object'}
$links=@(& "$env:SystemRoot\System32\fsutil.exe" hardlink list $old|Where-Object {$_ -match '^\\'})
if($LASTEXITCODE -ne 0 -or $links.Count -ne 1){throw 'Single hard-link identity unconfirmed'}
$sha=(Get-FileHash -LiteralPath $old -Algorithm SHA256).Hash
$validated=@()
foreach($candidate in @(Get-ChildItem -LiteralPath $profile.FullName -Directory -Filter 'DF-W07-Isolated-Slot-Candidate-*')){
 if($candidate.Attributes -band [IO.FileAttributes]::ReparsePoint){continue}
 $manifest=Join-Path $candidate.FullName 'cutover.private.json'
 $snap=Join-Path $candidate.FullName 'original-slot.private.snapshot'
 if(!(Test-Path -LiteralPath $manifest -PathType Leaf) -or !(Test-Path -LiteralPath $snap -PathType Leaf)){continue}
 if(@(Get-Item -LiteralPath $manifest,$snap -Force|Where-Object {$_.Attributes -band [IO.FileAttributes]::ReparsePoint}).Count){continue}
 $d=Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
 if($d.type -ceq 'W07_SLOT_MIGRATION_CANDIDATE_ONLY' -and $d.active -eq $false -and $d.capture_permitted -eq $false -and
    $d.old_journal_sha256 -eq $sha -and (Get-FileHash -LiteralPath $snap -Algorithm SHA256).Hash -eq $sha){$validated+=@($candidate)}
}
if($validated.Count -ne 1){throw 'No unique exact migration snapshot'}
$contents=[IO.File]::ReadAllText($old)
if($contents -cnotmatch '\ADF-W07-LOCAL-SLOT-V1 [a-f0-9]{32}\nHELD Q03_FILE (?<a>[a-f0-9]{32} [a-f0-9]{32})\nSETTLED Q03_FILE \k<a>\nHELD Q03_FILE [a-f0-9]{32} [a-f0-9]{32}\n\z'){throw 'Known current HELD journal not matched'}
$known=@(& "$env:SystemRoot\System32\logman.exe" query -ets 2>&1)
if($LASTEXITCODE -ne 0 -or @($known|Where-Object {$_ -match '(?i)(DistillFlow|(^|[\s\\_.-])DF[-_ ]*(W07|Q02|Q03))'}).Count){throw 'A known project session is active or cannot be checked'}
$receipt=Join-Path $oldRoot 'retirement-fence.private.json'
if(Test-Path -LiteralPath $receipt){throw 'Fence was already attempted, inspect before any repeat'}
$probeRoot=Join-Path $profile.FullName ('DF-W07-FenceTrial-'+[Guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $probeRoot
$probe=Join-Path $probeRoot 'readwrite-canary.txt'
[IO.File]::WriteAllText($probe,'synthetic canary only',[Text.UTF8Encoding]::new($false))
$canaryHash=(Get-FileHash -LiteralPath $probe -Algorithm SHA256).Hash
# Verify the exact operational refusal we will rely on before touching the old slot.
[IO.File]::SetAttributes($probe,([IO.File]::GetAttributes($probe) -bor [IO.FileAttributes]::ReadOnly))
if(!(Test-LegacyReadWriteDenied $probe) -or (Get-FileHash -LiteralPath $probe -Algorithm SHA256).Hash -ne $canaryHash){throw 'Read-only canary did not fail closed'}
$attrs=[IO.File]::GetAttributes($old)
if($attrs -band [IO.FileAttributes]::ReadOnly){throw 'Old slot pre-existing fence requires reconciliation'}
$lock=[IO.File]::Open($old,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
try{
 $heldHash=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($lock))
 if($heldHash -ne $sha){throw 'Original changed after preflight'}
 $private=[ordered]@{schema='W07_LEGACY_SLOT_READONLY_FENCE_V1';journal_sha256=$sha;old_state='DISPATCHED_STOPPED_HELD_UNACCEPTED';original_file_attributes=[int]$attrs;approved_scope='one exact old journal; no routing change';created_utc=[DateTimeOffset]::UtcNow.ToString('o');capture_permitted=$false}
 $record=[Text.UTF8Encoding]::new($false).GetBytes(($private|ConvertTo-Json -Compress))
 $h=[IO.File]::Open($receipt,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$h.Write($record,0,$record.Length);$h.Flush($true)}finally{$h.Dispose()}
 [IO.File]::SetAttributes($old,($attrs -bor [IO.FileAttributes]::ReadOnly))
}finally{$lock.Dispose()}
$readOnly=0 -ne ([IO.File]::GetAttributes($old) -band [IO.FileAttributes]::ReadOnly)
$refused=Test-LegacyReadWriteDenied $old
$unchanged=(Get-FileHash -LiteralPath $old -Algorithm SHA256).Hash -eq $sha
if(!$refused -or !$unchanged -or !$readOnly){throw 'Fence outcome not verified; no activation or retry'}
[ordered]@{fenced='OLD_JOURNAL_READWRITE_OPEN';legacy_open_denied_win32=5;journal_bytes_unchanged=$unchanged;held_history_retained=$true;read_only_attribute_verified=$readOnly;private_snapshot_verified=$true;direct_legacy_native_program_fenced=$false;production_routes_changed=$false;new_slot_activated=$false;etw_started=$false;rules_changed=$false}|ConvertTo-Json -Compress
