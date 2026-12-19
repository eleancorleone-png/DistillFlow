function Start-DF090BProcess([string]$Exe, [string]$Entry, [string[]]$Arguments) {
    $si = [Diagnostics.ProcessStartInfo]::new()
    $si.FileName = $Exe
    $si.UseShellExecute = $false
    $si.UserName = $userName
    $si.Domain = $env:COMPUTERNAME
    $si.Password = $secret
    $si.LoadUserProfile = $false
    $si.WorkingDirectory = $scratch
    $si.RedirectStandardOutput = $true
    $si.RedirectStandardError = $true
    $si.Environment.Clear()
    foreach ($n in @('SystemRoot', 'WINDIR', 'SystemDrive')) {
        $si.Environment[$n] = [Environment]::GetEnvironmentVariable($n)
    }
    foreach ($n in @('TEMP', 'TMP')) { $si.Environment[$n] = $scratch }
    foreach ($n in @('USERPROFILE', 'LOCALAPPDATA')) { $si.Environment[$n] = $testProfile }
    foreach ($arg in @('-I', '-B', '-S', $Entry) + $Arguments) {
        $si.ArgumentList.Add($arg)
    }
    [Diagnostics.Process]::Start($si)
}


function Receive-DF090BProcess($Proc, [string]$Mode, [string]$Expected = '') {
    $errorTask = $Proc.StandardError.ReadToEndAsync()
    if ($Expected) {
        $outTask = $Proc.StandardOutput.ReadToEndAsync()
        if (!$Proc.WaitForExit(25000) -or !$outTask.Wait(3000) -or !$errorTask.Wait(3000)) {
            throw "HOLD: 090 refusal timed out ($Mode)."
        }
        $lines = @($errorTask.Result.Trim() -split '\r?\n')
        if ($Proc.ExitCode -ne 2 -or $outTask.Result -cne '' -or $Expected -cnotin $lines) {
            $known = @($lines | Where-Object { $_ -cmatch '^(CI090_[A-Z_]+|WORKSPACE_INTEGER_REVIEW_HOLD)$' })
            throw "HOLD: 090 refusal mismatch ($Mode; exit $($Proc.ExitCode); $known)."
        }
        return
    }
    $urlTask = $Proc.StandardOutput.ReadLineAsync()
    if (!$urlTask.Wait(18000) -or !$urlTask.Result) { throw "HOLD: no 090 listener ($Mode)." }
    $pairTask = $Proc.StandardOutput.ReadLineAsync()
    if (!$pairTask.Wait(3000) -or !$pairTask.Result) { throw "HOLD: no 090 pairing ($Mode)." }
    $tail = $Proc.StandardOutput.ReadToEndAsync()
    $pairInput = ConvertTo-Json -InputObject @($urlTask.Result,$pairTask.Result) -Compress
    $pairInput | & $sealedPython -I -B -S $driverB $Mode $manifest089 $pinB
    if ($LASTEXITCODE -ne 0) { throw "HOLD: 090 paired HTTP contract ($Mode)." }
    if ($Mode -ceq 'no_confirm') {
        if ($Proc.HasExited -or @(Get-ChildItem -LiteralPath $child089 -Force).Count -ne 0) {
            throw 'HOLD: B pairing-only observation was not live and empty.'
        }
        return
    }
    if (!$Proc.WaitForExit(15000) -or !$tail.Wait(3000) -or !$errorTask.Wait(3000) -or
        $Proc.ExitCode -ne $(if ($Mode -ceq 'nonce') { 2 } else { 0 }) -or $tail.Result -cne '' -or
        $errorTask.Result -cne '') { throw "HOLD: 090 listener closure ($Mode; exit $($Proc.ExitCode))." }
}


function Read-DF090BWire([string[]]$Command) {
    $p = $null
    $buffer = [IO.MemoryStream]::new()
    try {
        $p = Start-DF090BProcess $sealedPython $pilotEntry $Command
        $err = $p.StandardError.ReadToEndAsync()
        $out = $p.StandardOutput.BaseStream.CopyToAsync($buffer)
        if (!$p.WaitForExit(25000) -or !$err.Wait(3000) -or !$out.Wait(3000) -or
            $p.ExitCode -ne 0 -or $err.Result -cne '' -or $buffer.Length -lt 2 -or
            $buffer.Length -gt 32768) { throw 'HOLD: B independent raw CLI failed.' }
        $raw = $buffer.ToArray()
        if ($raw[-1] -ne 10 -or $raw[-2] -eq 13 -or @($raw | Where-Object {$_ -eq 10}).Count -ne 1) {
            throw 'HOLD: B independent CLI row is not exact LF wire.'
        }
        return ,$raw
    } finally {
        Clear-DF090Process $p
        $buffer.Dispose()
    }
}

$grantB = Join-Path $ci089Root 'result-keep-090.json'
$pendingB = Join-Path $ci089Root 'result-keep-090.new'
$driverB = Join-Path $PSScriptRoot 'check_personal_cloud_ci_result_keep_090.py'
$leafB = Join-Path $child089 'task-result.json'
$availableB = @('workspace', '--review-task-bound-integer-proposal') + $base090.args
$commandB = $availableB + @('--ci090-result-keep')
$normalEntryB = Join-Path $scratch 'workspace\distillflow-personal-cloud@0.76.0\preview\launch.py'
$provenanceB = Join-Path (Split-Path (Split-Path $pilotEntry)) 'SOURCE-PROVENANCE.json'
$sourcePinB = (Get-FileHash -LiteralPath $provenanceB -Algorithm SHA256).Hash.ToLowerInvariant()
$handlesB = [Collections.Generic.List[Microsoft.Win32.SafeHandles.SafeFileHandle]]::new()
$recordsB = [ordered]@{}
try {
    foreach ($d in @($parent089, $child089)) {
        $h = [DF090Native]::CreateFileW($d, 0x80, 3, [IntPtr]::Zero, 3, 0x02200000, [IntPtr]::Zero)
        if ($h.IsInvalid) { $h.Dispose(); throw 'HOLD: B directory handle unavailable.' }
        $handlesB.Add($h)
    }
    $idsB = @(& $sealedPython -I -B -S $ci089Probe object-id $parent089
              & $sealedPython -I -B -S $ci089Probe object-id $child089)
    if ($idsB.Count -ne 2 -or @($idsB | Where-Object {$_ -cnotmatch '^\d+:\d+$'}).Count -or
        (Test-Path -LiteralPath $grantB) -or (Test-Path -LiteralPath $pendingB) -or
        @(Get-ChildItem -LiteralPath $child089 -Force).Count -ne 0) {
        throw 'HOLD: B unexpected initial state.'
    }
    # The credentialed final process runs unchanged 078 before any B grant or keep.
    $phase = 'ci090-b-independent-prior-078'
    [byte[]]$rawB = Read-DF090BWire (@('integer-data-review','--bound-evaluate') + $base090.args)
    $pinB = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($rawB)).ToLowerInvariant()
    $verdictB = [Text.Encoding]::UTF8.GetString($rawB) | ConvertFrom-Json -AsHashtable
    # The pinned 062 match fixture re-used by 089/090 has three ordered rows.
    $oracleB = @('10,7,10', '13,10,13', '8,5,8')
    $observedRowsB = @($verdictB.cases | ForEach-Object { '{0},{1},{2}' -f $_.expected,$_.baseline.actual,$_.candidate.actual })
    if ($verdictB.status -cne 'CANDIDATE_MATCHED' -or $observedRowsB.Count -ne $oracleB.Count -or
        ($observedRowsB -join ';') -cne ($oracleB -join ';') -or $verdictB.formal_acceptance -ne $false) {
        throw 'HOLD: B selected exact read-only 078 control not matched.'
    }
    $pB = $null
    try {
        $pB = Start-DF090BProcess $sealedPython $normalEntryB $availableB
        Receive-DF090BProcess $pB 'default'
    } finally { Clear-DF090Process $pB }
    $pB = $null
    try {
        $pB = Start-DF090BProcess $sealedPython $normalEntryB $commandB
        Receive-DF090BProcess $pB 'default_flag' 'WORKSPACE_INTEGER_REVIEW_HOLD'
    } finally { Clear-DF090Process $pB }
    if (@(Get-ChildItem -LiteralPath $child089 -Force).Count -ne 0) { throw 'HOLD: B default effect.' }
    foreach ($modeB in @('no_confirm', 'stop', 'nonce', 'wrong_sid', 'expired', 'target', 'occupied', 'keep')) {
        $phase = "ci090-b-$modeB"
        if ((Test-Path -LiteralPath $grantB) -or (Test-Path -LiteralPath $pendingB) -or
            @(Get-ChildItem -LiteralPath $child089 -Force).Count -ne 0) { throw 'HOLD: B stale state.' }
        $pB = $otherB = $null
        $occupiedId = $occupiedPin = $null
        if ($modeB -ceq 'occupied') {
            # Test-owned fixture, never counted as a product effect.
            $sentinel = [IO.File]::Open($leafB, 'CreateNew', 'Write', 'None')
            try { $sentinel.WriteByte(91) } finally { $sentinel.Dispose() }
            $occupiedId = & $sealedPython -I -B -S $driverB object-id $leafB
            if ($LASTEXITCODE -ne 0 -or $occupiedId -cnotmatch '^\d+:\d+$') { throw 'HOLD: B sentinel identity.' }
            $occupiedPin = (Get-FileHash -LiteralPath $leafB -Algorithm SHA256).Hash
        }
        try {
            $pB = Start-DF090BProcess $sealedPython $pilotEntry $commandB
            $idB = Get-DF090LaunchIdentity $pB
            $bodyB = [ordered]@{}
            foreach ($key in $base090.Keys) { $bodyB[$key] = $base090[$key] }
            $bodyB.schema = 'DF.CI.090.RESULT_KEEP/1'
            $bodyB.process_id = $idB.process_id
            $bodyB.process_creation_filetime = $idB.process_creation_filetime
            $bodyB.issued_unix = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
            $bodyB.expires_unix = $bodyB.issued_unix + 120
            $bodyB.leaf = 'task-result.json'
            $bodyB.source_provenance_sha256 = $sourcePinB
            $bodyB.bundle_sha256 = $ExpectedPilotBundleSha256
            if ($modeB -ceq 'wrong_sid') { $bodyB.sid = 'S-1-5-18' }
            if ($modeB -ceq 'expired') { $bodyB.issued_unix -= 121; $bodyB.expires_unix -= 121 }
            if ($modeB -ceq 'target') { $bodyB.child_identity = $bodyB.parent_identity }
            $bytesB = [Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $bodyB -Depth 8 -Compress))
            $pendingStreamB = [IO.File]::Open($pendingB, 'CreateNew', 'Write', 'None')
            try { $pendingStreamB.Write($bytesB, 0, $bytesB.Length) } finally { $pendingStreamB.Dispose() }
            Set-CI089Acl $pendingB $false $account.SID $false
            [IO.File]::Move($pendingB, $grantB)
            $grantPinB = (Get-FileHash -LiteralPath $grantB -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($modeB -ceq 'keep') {
                $otherB = Start-DF090BProcess $sealedPython $pilotEntry $commandB
                $otherIdB = Get-DF090LaunchIdentity $otherB
                if ($otherIdB.process_id -eq $idB.process_id -or $pB.HasExited -or
                    [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() -ge $bodyB.expires_unix) {
                    throw 'HOLD: B lacks simultaneous valid process contrast.'
                }
                Receive-DF090BProcess $otherB 'cross_process' 'CI090_PROCESS_IDENTITY_MISMATCH'
                if ($pB.HasExited -or [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() -ge $bodyB.expires_unix -or
                    @(Get-ChildItem -LiteralPath $child089 -Force).Count -ne 0) {
                    throw 'HOLD: B cross-process effect or invalid contrast.'
                }
                $recordsB.cross_process = $otherIdB
            }
            switch -CaseSensitive ($modeB) {
                'wrong_sid' { Receive-DF090BProcess $pB $modeB 'CI090_MANIFEST_SID' }
                'expired' { Receive-DF090BProcess $pB $modeB 'CI090_MANIFEST_EXPIRY' }
                'target' { Receive-DF090BProcess $pB $modeB 'WORKSPACE_INTEGER_REVIEW_HOLD' }
                'occupied' { Receive-DF090BProcess $pB $modeB 'WORKSPACE_INTEGER_REVIEW_HOLD' }
                default {
                    # Once the driver could POST the sole Keep, do not infer no effect from failed transport.
                    if ($modeB -ceq 'keep') { $ci090BRetainScratch = $true }
                    Receive-DF090BProcess $pB $modeB
                }
            }
            $exitB = $null
            if ($modeB -ceq 'no_confirm') { Clear-DF090Process $pB; $pB = $null }
            else { $exitB = $pB.ExitCode }
            $observedB = @(Get-ChildItem -LiteralPath $child089 -Force)
            $wantLeafB = $modeB -cin @('occupied','keep')
            if ((Get-FileHash -LiteralPath $grantB -Algorithm SHA256).Hash.ToLowerInvariant() -cne $grantPinB -or
                $observedB.Count -ne [int]$wantLeafB -or ($wantLeafB -and $observedB[0].Name -cne 'task-result.json') -or
                @(Get-ChildItem -LiteralPath $parent089 -Force).Count -ne 1) {
                throw 'HOLD: B destination or grant drift; no retry.'
            }
            if ($modeB -ceq 'occupied') {
                $afterSentinel = & $sealedPython -I -B -S $driverB object-id $leafB
                if ($LASTEXITCODE -ne 0 -or $afterSentinel -cne $occupiedId -or
                    (Get-FileHash -LiteralPath $leafB -Algorithm SHA256).Hash -cne $occupiedPin) {
                    throw 'HOLD: B sentinel identity or bytes changed.'
                }
                Remove-Item -LiteralPath $leafB -ErrorAction Stop
            }
            $recordsB[$modeB] = @{ identity=$idB; grant_sha256=$grantPinB; exit=$exitB }
        } finally {
            Clear-DF090Process $otherB
            Clear-DF090Process $pB
            Remove-Item -LiteralPath $grantB,$pendingB -ErrorAction SilentlyContinue
        }
    }
    $retainedIdB = & $sealedPython -I -B -S $driverB object-id $leafB
    if ($LASTEXITCODE -ne 0 -or $retainedIdB -cnotmatch '^\d+:\d+$') {
        throw 'HOLD: B independent exact ordinary file identity unavailable.'
    }
    $retainedB = [IO.File]::ReadAllBytes($leafB)
    if ([Convert]::ToBase64String($retainedB) -cne [Convert]::ToBase64String($rawB)) {
        throw 'HOLD: B external leaf bytes differ from prior independent 078.'
    }
    $phase = 'ci090-b-independent-082'
    $sourceB = Join-Path $ci089Root 'roles'
    $awayB = Join-Path $ci089Root 'roles-after-keep'
    [IO.Directory]::Move($sourceB, $awayB)
    if (Test-Path -LiteralPath $sourceB) { throw 'HOLD: B old source remained.' }
    [byte[]]$readBackB = Read-DF090BWire @('task-bound-verdict-readback','--file',$leafB,'--expected-sha256',$pinB)
    if ([Convert]::ToBase64String($readBackB) -cne [Convert]::ToBase64String($rawB)) {
        throw 'HOLD: B external fresh 082 did not return exact prior bytes.'
    }
    $afterLeafIdB = & $sealedPython -I -B -S $driverB object-id $leafB
    if ($LASTEXITCODE -ne 0 -or $afterLeafIdB -cne $retainedIdB) {
        throw 'HOLD: B retained file was replaced.'
    }
    $afterIdsB = @(& $sealedPython -I -B -S $ci089Probe object-id $parent089
                   & $sealedPython -I -B -S $ci089Probe object-id $child089)
    if (($idsB -join ';') -cne ($afterIdsB -join ';') -or @(Get-ChildItem -LiteralPath $child089 -Force).Count -ne 1) {
        throw 'HOLD: B native final shape drift.'
    }
    $ci090BReceipt = [ordered]@{ status='WINDOWS_NATIVE_SYNTHETIC_RESULT_KEEP_090_PASS';
        candidate=$env:GITHUB_SHA; retained_sha256=$pinB; exact_pre_effect_078_wire=$true;
        separate_082_source_paths_absent=$true; one_synthetic_effect=$true; normal_stop_only=$true;
        no_confirm_live_before_witness_shutdown=$true; native_directory_ids=$idsB; retained_native_id=$retainedIdB; tests=$recordsB;
        target_check='signed_expected_native_id_mismatch_before_pair';
        sentinel_check='preexisting_test_fixture_before_pair';
        replay_scope='same nonce after terminal response, or listener unavailable';
        unknown_after_possible_publish_injected=$false; formal_acceptance=$false }
    $ci090BRetainScratch = $false
} catch {
    if ($ci090BRetainScratch) {
        $ci090BReceipt = [ordered]@{ status='WINDOWS_NATIVE_SYNTHETIC_RESULT_KEEP_090_UNKNOWN';
            candidate=$env:GITHUB_SHA; phase=$phase; scratch_cleanup_deferred=$true;
            retained_beyond_hosted_runner_teardown=$false; retry_authorized=$false;
            bounded_observation='UNAVAILABLE'; formal_acceptance=$false }
        try {
            $observedIdB = & $sealedPython -I -B -S $ci089Probe object-id $child089
            if ($LASTEXITCODE -eq 0 -and $idsB.Count -eq 2 -and $observedIdB -ceq $idsB[1]) {
                # Still holding original target chain without FILE_SHARE_DELETE.
                # Only fixed names; no file contents, wildcard scan, or removal.
                foreach ($nameB in @('_ci090-stage.tmp','task-result.json')) {
                    $objectB = Get-Item -LiteralPath (Join-Path $child089 $nameB) -Force -ErrorAction SilentlyContinue
                    $ci090BReceipt[$nameB] = if ($null -eq $objectB) {'not_observed'} elseif (
                        $objectB.PSIsContainer -or ($objectB.Attributes -band [IO.FileAttributes]::ReparsePoint)
                    ) {'present_unsafe'} else {'present'}
                }
                $ci090BReceipt.bounded_observation = 'FIXED_NAMES_ONLY'
            }
        } catch { $ci090BReceipt.bounded_observation = 'UNAVAILABLE' }
    }
    throw
} finally { foreach ($h in $handlesB) { $h.Dispose() } }
