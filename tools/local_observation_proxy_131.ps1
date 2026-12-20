# Trusted hosted observer: bounded binary relay and isolated readback only.
# All MCP/product children inherit the already-provisioned ordinary account.
function Invoke-DF131Observation($Config, $Stage, $OrdinaryStart, $ObserverRoot, $Python, $WitnessPath, $Account, $RunnerSid, $Processes) {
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
    public static async Task<byte[]> Copy(Stream input, Stream output) {
        byte[] chunk = new byte[4096];
        using(var record = new MemoryStream()) {
            try {
                int n;
                while ((n = await input.ReadAsync(chunk, 0, chunk.Length).ConfigureAwait(false)) != 0) {
                    if (record.Length + n > 32768) throw new InvalidDataException("DF131_BOUND");
                    record.Write(chunk, 0, n);
                    await output.WriteAsync(chunk, 0, n).ConfigureAwait(false);
                    await output.FlushAsync().ConfigureAwait(false);
                }
                return record.ToArray();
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
        $server=Start-DF131Ordinary $Config.argv $Config.environment
        $client=Start-DF131Ordinary @('-I','-B','-S',$ordinaryWitness,'client',$Config.sdk,
                                     $Config.selector,$Config.binding,$expectedDigest) @{}
        # No raw input or output is sent to the runner log.
        $req=[DF131Pipe]::Copy($client.StandardOutput.BaseStream,$server.StandardInput.BaseStream)
        $res=[DF131Pipe]::Copy($server.StandardOutput.BaseStream,$client.StandardInput.BaseStream)
        $serverErr=[DF131Pipe]::DrainError($server.StandardError.BaseStream)
        $clientErr=[DF131Pipe]::DrainError($client.StandardError.BaseStream)
        $pair=[Threading.Tasks.Task[]]@($req,$res,$serverErr,$clientErr)
        try { $closed=[Threading.Tasks.Task]::WaitAll($pair,45000) }
        catch { throw 'DF131_WIRE_PIPE_UNKNOWN_NO_REPLAY' }
        if (!$closed) { throw 'DF131_WIRE_WAIT_UNKNOWN_NO_REPLAY' }
        if (!$client.WaitForExit(5000)) { throw 'DF131_CLIENT_EOF_UNKNOWN_NO_REPLAY' }
        if (!$server.WaitForExit(5000)) { throw 'DF131_SERVER_EOF_UNKNOWN_NO_REPLAY' }
        if ($clientErr.Result -or $serverErr.Result) { throw 'DF131_WIRE_STDERR_UNKNOWN_NO_REPLAY' }
        if ($client.ExitCode -ne 0) { throw 'DF131_CLIENT_EXIT_UNKNOWN_NO_REPLAY' }
        if ($server.ExitCode -ne 0) { throw 'DF131_SERVER_EXIT_UNKNOWN_NO_REPLAY' }
        $request=Join-Path $dir 'request.bin'
        $response=Join-Path $dir 'response.bin'
        Save-DF131Fresh $request $req.Result
        Save-DF131Fresh $response $res.Result
        $record=@{occurrence=$id; reserve_sha256=$reservePin
                  request_sha256=(Get-FileHash -LiteralPath $request -Algorithm SHA256).Hash.ToLowerInvariant()
                  response_sha256=(Get-FileHash -LiteralPath $response -Algorithm SHA256).Hash.ToLowerInvariant()}
        Save-DF131Json (Join-Path $dir 'sealed.json') $record
        $records += [pscustomobject]@{Directory=$dir; Occurrence=$id; Reservation=$reservation}
    }
    foreach ($row in $records) { Read-DF131Verify $row.Directory $row.Occurrence 'MATCH_SYNTHETIC_OBSERVED_OCCURRENCE' }
    if ($records[0].Occurrence -ceq $records[1].Occurrence) { throw 'DF131_OCCURRENCE_REUSE' }
    Read-DF131Verify $records[0].Directory $records[1].Occurrence 'DENY'
    # Observer-only negative derived from the first completed run: omit capture
    # on purpose, do not claim a real lost run and do not restart either child.
    $missing=Join-Path $ObserverRoot 'withheld-evidence'
    $null=New-Item -Path $missing -ItemType Directory
    Save-DF131Json (Join-Path $missing 'reserve.json') $records[0].Reservation
    Read-DF131Verify $missing $records[0].Occurrence 'UNKNOWN_MISSING_CAPTURE'
    return @{status='DF131_OBSERVED_SYNTHETIC_STDIO'; separate_observer=$true; access_denial=$true;
             ordinary_client_and_product=$true; fresh_exact_readback=$true;
             same_body_wrong_occurrence_rejected=$true; derivative_missing_unknown_no_replay=$true;
             formal_acceptance=$false}
}
