# Trusted hosted observer: bounded binary relay and isolated readback only.
# All MCP/product children inherit the already-provisioned ordinary account.
function Invoke-DF131Observation($Config, $Stage, $OrdinaryStart, $ObserverRoot, $Python, $WitnessPath, $Account, $RunnerSid, $Processes) {
    if ($env:GITHUB_RUN_ATTEMPT -cne '1') { throw 'DF133_RUN_ALREADY_ATTEMPTED' }
    if ($RunnerSid -ceq $Account.SID.Value -or $Config.candidate_sid -cne $Account.SID.Value -or
        $Config.command -ine $Python -or $Config.sdk -ine (Join-Path (Split-Path -Parent $Stage) 'inputs\sdk') -or
        $Config.argv.Count -ne 4 -or
        $Config.argv[0] -cne '-I' -or $Config.argv[1] -cne '-B' -or $Config.argv[2] -cne '-S' -or
        $Config.argv[3] -ine (Join-Path $Stage 'host-contract\server\launch.py') -or
        $Config.environment.Count -ne 1 -or $Config.environment.DF_LOCAL_SELECTION_SHA256 -cnotmatch '^[0-9a-f]{64}$' -or
        $Config.selector -cnotmatch '^[0-9a-f]{32}$' -or $Config.binding -cnotmatch '^[0-9a-f]{64}$' -or
        $Config.expected_body_sha256 -cnotmatch '^[0-9a-f]{64}$') { throw 'DF131_ROLE_OR_LAUNCH' }
    $acl=Get-Acl -LiteralPath $ObserverRoot
    $aclOwner=$acl.GetOwner([Security.Principal.SecurityIdentifier]).Value
    $allowed=@($RunnerSid,'S-1-5-18')
    $aclSids=$acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]) |
        ForEach-Object { $_.IdentityReference.Value }
    if (!$acl.AreAccessRulesProtected -or $aclOwner -cne $RunnerSid -or
        (@($aclSids | Where-Object { $_ -cnotin $allowed }).Count -ne 0)) { throw 'DF131_OBSERVER_DACL' }

    $expectedDigest=& $Python -I -B -S $WitnessPath oracle $Config.binding $RunnerSid
    if ($LASTEXITCODE -ne 0 -or @($expectedDigest).Count -ne 1 -or $expectedDigest -cnotmatch '^[0-9a-f]{64}$' -or
        $expectedDigest -cne $Config.expected_body_sha256) { throw 'DF131_INDEPENDENT_FIXTURE_ORACLE' }

    Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Threading.Tasks;
public static class DF131Pipe {
    public static async Task<int> DrainError(Stream input) {
        byte[] bytes = new byte[257];
        int total = 0, n;
        while (total < bytes.Length &&
               (n = await input.ReadAsync(bytes, total, bytes.Length - total).ConfigureAwait(false)) > 0) total += n;
        return total;
    }
    public static async Task Copy(Stream input, Stream output, string capture) {
        byte[] chunk = new byte[4096];
        using(var record = new FileStream(capture, FileMode.CreateNew, FileAccess.Write, FileShare.Read, 4096, FileOptions.WriteThrough)) {
            try {
                int n;
                while ((n = await input.ReadAsync(chunk, 0, chunk.Length).ConfigureAwait(false)) != 0) {
                    if (record.Length + n > 32768) throw new InvalidDataException("DF131_BOUND");
                    record.Write(chunk, 0, n);
                    record.Flush(true); // Persist the original observation before forwarding.
                    await output.WriteAsync(chunk, 0, n).ConfigureAwait(false);
                    await output.FlushAsync().ConfigureAwait(false);
                }
                record.Flush(true);
            } finally { output.Close(); }
        }
    }
}
'@
    function Save-DF131Fresh([string]$Path,[byte[]]$Raw) {
        if (!$Raw -or $Raw.Length -gt 32768) { throw 'DF131_FILE_BOUND' }
        $target=[IO.File]::Open($Path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        try { $target.Write($Raw,0,$Raw.Length); $target.Flush($true) } finally { $target.Dispose() }
    }
    function Save-DF131Json([string]$Path,$Record) {
        $bytes=[Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $Record -Compress))
        Save-DF131Fresh $Path $bytes
    }
    function Start-DF131Ordinary($ArgsList, $AdditionalEnvironment) {
        $start=[Diagnostics.ProcessStartInfo]::new()
        $start.FileName=$Python
        $start.UseShellExecute=$false
        $start.WorkingDirectory=$Stage
        $start.RedirectStandardInput=$true
        $start.RedirectStandardOutput=$true
        $start.RedirectStandardError=$true
        $start.LoadUserProfile=$OrdinaryStart.LoadUserProfile
        $start.UserName=$OrdinaryStart.UserName
        $start.Domain=$OrdinaryStart.Domain
        $start.Password=$OrdinaryStart.Password
        $start.Environment.Clear()
        foreach ($key in $OrdinaryStart.Environment.Keys) { $start.Environment[$key]=$OrdinaryStart.Environment[$key] }
        $start.Environment['DF131_EXPECTED_NATIVE_SID']=$Account.SID.Value
        foreach ($key in $AdditionalEnvironment.Keys) { $start.Environment[$key]=$AdditionalEnvironment[$key] }
        foreach ($arg in $ArgsList) { $start.ArgumentList.Add([string]$arg) }
        $child=[Diagnostics.Process]::new()
        $child.StartInfo=$start
        if (!$child.Start()) { $child.Dispose(); throw 'DF131_ORDINARY_START' }
        $Processes.Add([pscustomobject]@{P=$child})
        return $child
    }
    function Read-DF131Verify($Directory,$Occurrence,$Expected) {
        $result=& $Python -I -B -S $WitnessPath verify $Directory $Occurrence $Config.binding $RunnerSid
        if (($Expected -ceq 'DENY' -and ($LASTEXITCODE -ne 2 -or $result)) -or
            ($Expected -cne 'DENY' -and ($LASTEXITCODE -ne 0 -or $result -cne $Expected))) {
            throw 'DF131_FRESH_VERIFY'
        }
    }

    function Report-DF133Occurrence([string]$Id,[string]$Terminal,[string]$Comparison,
                                     [bool]$Stable,[string]$Req,[string]$Res,[bool]$BeforeExit) {
        $public=@{occurrence=$Id; terminal=$Terminal; comparison=$Comparison
                  original_read_while_peers_live=$BeforeExit; stable_capture=$Stable
                  observation_scope='SEPARATE_FROM_CANDIDATE_SAME_HOST_OBSERVER'
                  retention_scope='EPHEMERAL_OBSERVER_ORIGINAL_THIS_JOB_ONLY'}
        foreach ($side in @('request','response')) {
            $target=if ($side -ceq 'request') {$Req} else {$Res}
            $entry=@{bytes=$null; sha256=$null}
            if ($Stable -and (Test-Path -LiteralPath $target -PathType Leaf)) {
                try {
                    $size=(Get-Item -LiteralPath $target).Length
                    if ($size -ge 0 -and $size -le 32768) {
                        $entry=@{bytes=$size; sha256=(Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()}
                    }
                } catch {}
            }
            $public[$side]=$entry
        }
        Write-Host ("DF133_OCCURRENCE_SAFE "+(ConvertTo-Json -InputObject $public -Compress -Depth 3))
    }

    $records=@()
    $ordinaryWitness=Join-Path (Split-Path -Parent $Config.sdk) 'local_observation_131.py'
    foreach ($index in @(1,2)) {
        $id=[Guid]::NewGuid().ToString('N')
        $dir=Join-Path $ObserverRoot ('observed-'+$index)
        $null=New-Item -Path $dir -ItemType Directory
        $reserve=Join-Path $dir 'reserve.json'
        $reservation=@{occurrence=$id; binding=$Config.binding; selector=$Config.selector
                       expected_body_sha256=$expectedDigest
                       candidate_sid=$Config.candidate_sid; observer_sid=$RunnerSid}
        Save-DF131Json $reserve $reservation
        $reservePin=(Get-FileHash -LiteralPath $reserve -Algorithm SHA256).Hash.ToLowerInvariant()
        $request=Join-Path $dir 'request.bin'
        $response=Join-Path $dir 'response.bin'
        $scenario=if ($index -eq 1) { 'normal' } else { 'deliberate-nonclean' }
        $barrier=Join-Path (Split-Path -Parent $Config.sdk) ('release-'+$index)
        if (Test-Path -LiteralPath $barrier) { throw 'DF133_BARRIER_OCCUPIED' }
        $server=Start-DF131Ordinary $Config.argv $Config.environment
        $client=Start-DF131Ordinary @('-I','-B','-S',$ordinaryWitness,'client',$Config.sdk,
                                     $Config.selector,$Config.binding,$expectedDigest,$scenario,$barrier) @{}
        # Capture paths are owned by the external observer, not visible or
        # writable by either ordinary endpoint. No raw bytes enter the log.
        $req=[DF131Pipe]::Copy($client.StandardOutput.BaseStream,$server.StandardInput.BaseStream,$request)
        $res=[DF131Pipe]::Copy($server.StandardOutput.BaseStream,$client.StandardInput.BaseStream,$response)
        $serverErr=[DF131Pipe]::DrainError($server.StandardError.BaseStream)
        $clientErr=[DF131Pipe]::DrainError($client.StandardError.BaseStream)
        $pair=[Threading.Tasks.Task[]]@($req,$res,$serverErr,$clientErr)
        $beforeExit=$false
        $probeWatch=[Diagnostics.Stopwatch]::StartNew()
        while ($probeWatch.ElapsedMilliseconds -lt 18000 -and !$client.HasExited -and !$server.HasExited) {
            if ((Test-Path -LiteralPath $request) -and (Test-Path -LiteralPath $response)) {
                $live=& $Python -I -B -S $WitnessPath inflight $dir $Config.binding $RunnerSid
                if ($LASTEXITCODE -eq 0 -and $live -ceq 'IN_FLIGHT_PERSISTED_PAIR_MATCH' -and
                    !$client.HasExited -and !$server.HasExited) { $beforeExit=$true; break }
            }
            Start-Sleep -Milliseconds 150
        }
        $settled=$false
        $allExited=$false
        $clean=$false
        $fixtureNonclean=$false
        if ($beforeExit) {
            # Only the observer can create this file in read-only native inputs.
            # Both exact original directions were read from disk before release.
            Save-DF131Fresh $barrier ([byte[]]@(49))
            if ($scenario -ceq 'normal') {
                try { $settled=[Threading.Tasks.Task]::WaitAll($pair,17000) } catch { $settled=$false }
                $allExited=$client.WaitForExit(2000) -and $server.WaitForExit(2000)
                $clean=$settled -and $allExited -and !$clientErr.Result -and !$serverErr.Result -and
                       $client.ExitCode -eq 0 -and $server.ExitCode -eq 0
            } else {
                try { $planes=[Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]@($req,$res),14000) }
                catch { $planes=$false }
                $fixtureNonclean=$planes -and $server.WaitForExit(2000) -and $server.ExitCode -eq 0 -and
                                 !$client.HasExited -and !$client.WaitForExit(1200)
                if ($fixtureNonclean) {
                    $client.Kill()
                    $allExited=$client.WaitForExit(3000) -and $server.HasExited
                    try { $settled=[Threading.Tasks.Task]::WaitAll($pair,4000) } catch { $settled=$false }
                    $fixtureNonclean=$allExited -and $settled -and !$clientErr.Result -and !$serverErr.Result
                }
            }
        }
        if (!$settled -or !$allExited) {
            foreach ($child in @($client,$server)) {
                if (!$child.HasExited) { $child.Kill(); $null=$child.WaitForExit(3000) }
            }
            # Do not read files with concurrent writer tasks, and never retry.
            try { $null=[Threading.Tasks.Task]::WaitAll($pair,5000) } catch {}
        }
        if (!$req.IsCompleted -or !$res.IsCompleted) {
            Report-DF133Occurrence $id 'UNKNOWN' 'CAPTURE_UNSTABLE' $false $request $response $beforeExit
            throw 'DF133_CAPTURE_IN_PROGRESS_UNKNOWN_NO_REPLAY'
        }
        if (!(Test-Path -LiteralPath $request -PathType Leaf) -or !(Test-Path -LiteralPath $response -PathType Leaf)) {
            Report-DF133Occurrence $id 'UNKNOWN' 'DIRECTION_MISSING' $true $request $response $beforeExit
            throw 'DF133_REAL_TERMINAL_UNKNOWN_INCOMPLETE_NO_REPLAY'
        }
        $record=@{occurrence=$id; reserve_sha256=$reservePin
                  request_sha256=(Get-FileHash -LiteralPath $request -Algorithm SHA256).Hash.ToLowerInvariant()
                  response_sha256=(Get-FileHash -LiteralPath $response -Algorithm SHA256).Hash.ToLowerInvariant()
                  terminal=$(if ($clean) {'CLEAN'} else {'UNKNOWN'})}
        Save-DF131Json (Join-Path $dir 'sealed.json') $record
        if ($beforeExit -and $clean -and $scenario -ceq 'normal') {
            $outcome='MATCH_SYNTHETIC_OBSERVED_OCCURRENCE'
        } elseif ($beforeExit -and $fixtureNonclean -and $scenario -ceq 'deliberate-nonclean') {
            $outcome='RETAINED_COMPLETE_TERMINAL_UNKNOWN'
        } else {
            # Readback logs status only. This is a real unexpected failure;
            # no subsequent fixture is started and no same occurrence reruns.
            $observed=& $Python -I -B -S $WitnessPath verify $dir $id $Config.binding $RunnerSid
            if ($LASTEXITCODE -eq 0 -and $observed -ceq 'RETAINED_COMPLETE_TERMINAL_UNKNOWN') {
                Report-DF133Occurrence $id 'UNKNOWN' 'RETAINED_COMPLETE_TERMINAL_UNKNOWN' $true $request $response $beforeExit
                throw 'DF133_REAL_TERMINAL_UNKNOWN_COMPLETE_NO_REPLAY'
            }
            Report-DF133Occurrence $id 'UNKNOWN' 'INCOMPLETE_OR_UNVERIFIED' $true $request $response $beforeExit
            throw 'DF133_REAL_TERMINAL_UNKNOWN_INCOMPLETE_NO_REPLAY'
        }
        try {
            Read-DF131Verify $dir $id $outcome
        } catch {
            Report-DF133Occurrence $id $record.terminal 'INDEPENDENT_READBACK_REFUSED' $true $request $response $beforeExit
            throw
        }
        Report-DF133Occurrence $id $record.terminal $outcome $true $request $response $beforeExit
        $records += [pscustomobject]@{Directory=$dir; Occurrence=$id; Reservation=$reservation; Outcome=$outcome}
    }
    if ($records[0].Occurrence -ceq $records[1].Occurrence) { throw 'DF131_OCCURRENCE_REUSE' }
    Read-DF131Verify $records[0].Directory $records[1].Occurrence 'DENY'
    # Independent negative derivatives of the first exact run, not claimed live
    # interruptions. Do not mutate the source or retry either process.
    $missing=Join-Path $ObserverRoot 'withheld-evidence'
    $null=New-Item -Path $missing -ItemType Directory
    Save-DF131Json (Join-Path $missing 'reserve.json') $records[0].Reservation
    Read-DF131Verify $missing $records[0].Occurrence 'UNKNOWN_MISSING_CAPTURE'
    $partial=Join-Path $ObserverRoot 'partial-evidence'
    $null=New-Item -Path $partial -ItemType Directory
    $partialReserve=Join-Path $partial 'reserve.json'
    Save-DF131Fresh $partialReserve ([IO.File]::ReadAllBytes((Join-Path $records[0].Directory 'reserve.json')))
    $partialRequest=Join-Path $partial 'request.bin'
    Save-DF131Fresh $partialRequest ([IO.File]::ReadAllBytes((Join-Path $records[0].Directory 'request.bin')))
    $partialResponse=Join-Path $partial 'response.bin'
    $full=[IO.File]::ReadAllBytes((Join-Path $records[0].Directory 'response.bin'))
    $end=$full.Length-1
    while ($end -ge 0 -and ($full[$end] -eq 10 -or $full[$end] -eq 13)) { $end-- }
    if ($end -lt 1) { throw 'DF133_PARTIAL_SCOPE' }
    Save-DF131Fresh $partialResponse ([byte[]]($full[0..$end]))
    $seal=@{occurrence=$records[0].Occurrence; terminal='UNKNOWN'
            reserve_sha256=(Get-FileHash -LiteralPath $partialReserve -Algorithm SHA256).Hash.ToLowerInvariant()
            request_sha256=(Get-FileHash -LiteralPath $partialRequest -Algorithm SHA256).Hash.ToLowerInvariant()
            response_sha256=(Get-FileHash -LiteralPath $partialResponse -Algorithm SHA256).Hash.ToLowerInvariant()}
    Save-DF131Json (Join-Path $partial 'sealed.json') $seal
    Read-DF131Verify $partial $records[0].Occurrence 'UNKNOWN_PARTIAL_OR_INCONSISTENT_CAPTURE'
    return @{status='DF133_RETAINED_SYNTHETIC_STDIO_DISTINCT_TERMINAL'; separate_observer=$true; access_denial=$true;
             ordinary_client_and_product=$true; fresh_exact_readback=$true;
             both_directions_persisted_while_both_peers_live=$true; deliberate_stall_data_plane_closed=$true;
             same_body_wrong_occurrence_reservation_metadata_rejected=$true; derivative_missing_unknown_no_replay=$true;
             derivative_partial_never_passed=$true; retained_complete_nonclean_not_passed=$true;
             formal_acceptance=$false}
}
