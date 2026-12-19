# Dot-sourced only by the trusted outer 090 Windows witness, after native sealing.
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
public static class DF090Native {
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern uint GetProcessId(SafeProcessHandle process);
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern bool GetProcessTimes(SafeProcessHandle process, out long created,
        out long exited, out long kernel, out long user);
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    public static extern SafeFileHandle CreateFileW(string path, uint access, uint share,
        IntPtr security, uint creation, uint flags, IntPtr template);
}
'@

function Start-DF090Process([string]$Exe, [string]$Entry, [bool]$Pilot) {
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
    foreach ($arg in @('-I', '-B', '-S', $Entry, 'workspace', '--review-task-bound-integer-proposal') + $base090.args) {
        $si.ArgumentList.Add($arg)
    }
    if ($Pilot) { $si.ArgumentList.Add('--ci090-admission') }
    [Diagnostics.Process]::Start($si)
}

function Get-DF090LaunchIdentity($Proc) {
    $handle = $Proc.SafeHandle
    $nativePid = [DF090Native]::GetProcessId($handle)
    [long]$birthday = 0
    [long]$end = 0
    [long]$kernel = 0
    [long]$userTime = 0
    if ($nativePid -eq 0 -or ![DF090Native]::GetProcessTimes($handle, [ref]$birthday, [ref]$end,
            [ref]$kernel, [ref]$userTime) -or $birthday -le 0 -or $end -ne 0) {
        throw 'HOLD: native launch identity unavailable.'
    }
    @{ process_id = $nativePid; process_creation_filetime = $birthday }
}

function Receive-DF090Process($Proc, [string]$Mode, [string]$Expected = '') {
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
    $pairInput | & $sealedPython -I -B -S $driver090 $Mode $manifest089
    if ($LASTEXITCODE -ne 0) { throw "HOLD: 090 paired HTTP contract ($Mode)." }
    if (!$Proc.WaitForExit(15000) -or !$tail.Wait(3000) -or !$errorTask.Wait(3000) -or
        $Proc.ExitCode -ne $(if ($Mode -ceq 'nonce') { 2 } else { 0 }) -or $tail.Result -cne '' -or
        $errorTask.Result -cne '') { throw "HOLD: 090 listener closure ($Mode; exit $($Proc.ExitCode))." }
}

function Clear-DF090Process($Proc) {
    if ($null -eq $Proc) { return }
    try {
        if (!$Proc.HasExited) {
            $Proc.Kill($true)
            if (!$Proc.WaitForExit(10000)) { throw 'HOLD: 090 process tree cleanup.' }
        }
    } finally { $Proc.Dispose() }
}

$grant090 = Join-Path $ci089Root 'admission-090.json'
$pending090 = Join-Path $ci089Root 'admission-090.new'
$driver090 = Join-Path $PSScriptRoot 'check_personal_cloud_ci_process_090.py'
$base090 = Get-Content -LiteralPath $manifest089 -Raw | ConvertFrom-Json -AsHashtable
$directoryHandles090 = [Collections.Generic.List[Microsoft.Win32.SafeHandles.SafeFileHandle]]::new()
$records090 = [ordered]@{}
try {
    foreach ($dir090 in @($parent089, $child089)) {
        $dirHandle = [DF090Native]::CreateFileW($dir090, 0x80, 3, [IntPtr]::Zero, 3, 0x02200000, [IntPtr]::Zero)
        if ($dirHandle.IsInvalid) { $dirHandle.Dispose(); throw 'HOLD: 090 directory handle unavailable.' }
        $directoryHandles090.Add($dirHandle)
    }
    $parents090 = @(& $sealedPython -I -B -S $ci089Probe object-id $parent089
                   & $sealedPython -I -B -S $ci089Probe object-id $child089)
    if ($parents090.Count -ne 2 -or @($parents090 | Where-Object {$_ -cnotmatch '^\d+:\d+$'}).Count) {
        throw 'HOLD: 090 directory IDs unavailable.'
    }
    $normalEntry090 = Join-Path $scratch 'workspace\distillflow-personal-cloud@0.76.0\preview\launch.py'
    $normalProbe090 = $null
    try {
        $normalProbe090 = Start-DF090Process $sealedPython $normalEntry090 $false
        Receive-DF090Process $normalProbe090 'default'
    } finally { Clear-DF090Process $normalProbe090 }
    try {
        $normalProbe090 = Start-DF090Process $sealedPython $normalEntry090 $true
        Receive-DF090Process $normalProbe090 'default_flag' 'WORKSPACE_INTEGER_REVIEW_HOLD'
    } finally { Clear-DF090Process $normalProbe090 }
    foreach ($mode090 in @('keep', 'stop', 'nonce', 'wrong_sid', 'expired', 'malformed')) {
        $phase = "ci090-$mode090"
        if ((Test-Path -LiteralPath $grant090) -or (Test-Path -LiteralPath $pending090)) {
            throw 'HOLD: stale 090 issuance material.'
        }
        $first090 = $other090 = $null
        try {
            $first090 = Start-DF090Process $sealedPython $pilotEntry $true
            $identity090 = Get-DF090LaunchIdentity $first090
            $grantBody = [ordered]@{}
            foreach ($key in $base090.Keys) { $grantBody[$key] = $base090[$key] }
            $grantBody.schema = 'DF.CI.090.ADMISSION/1'
            $grantBody.process_id = $identity090.process_id
            $grantBody.process_creation_filetime = $identity090.process_creation_filetime
            $grantBody.issued_unix = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
            $grantBody.expires_unix = $grantBody.issued_unix + 120
            if ($mode090 -ceq 'wrong_sid') { $grantBody.sid = 'S-1-5-18' }
            if ($mode090 -ceq 'expired') { $grantBody.issued_unix -= 121; $grantBody.expires_unix -= 121 }
            $wire090 = if ($mode090 -ceq 'malformed') { '{"schema":' } else { ConvertTo-Json -InputObject $grantBody -Depth 8 -Compress }
            # Create new (no clobber), seal before visibility, and then publish by same-directory rename.
            $stream090 = [IO.File]::Open($pending090, 'CreateNew', 'Write', 'None')
            try {
                $bytes090 = [Text.Encoding]::UTF8.GetBytes($wire090)
                $stream090.Write($bytes090, 0, $bytes090.Length)
            } finally { $stream090.Dispose() }
            Set-CI089Acl $pending090 $false $account.SID $false
            [IO.File]::Move($pending090, $grant090)
            $grantPin090 = (Get-FileHash -LiteralPath $grant090 -Algorithm SHA256).Hash
            if ($mode090 -ceq 'keep') {
                $other090 = Start-DF090Process $sealedPython $pilotEntry $true
                $otherIdentity = Get-DF090LaunchIdentity $other090
                if ($identity090.process_id -eq $otherIdentity.process_id -or $first090.HasExited -or
                    [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() -ge $grantBody.expires_unix) {
                    throw 'HOLD: independent live process contrast missing.'
                }
                Receive-DF090Process $other090 'cross_process' 'CI090_PROCESS_IDENTITY_MISMATCH'
                if ($first090.HasExited -or [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() -ge $grantBody.expires_unix) {
                    throw 'HOLD: process contrast did not preserve live issuer grant.'
                }
                $records090.cross_process = @{ reason='CI090_PROCESS_IDENTITY_MISMATCH'; identity=$otherIdentity }
            }
            switch -CaseSensitive ($mode090) {
                'wrong_sid' { Receive-DF090Process $first090 $mode090 'CI090_MANIFEST_SID' }
                'expired' { Receive-DF090Process $first090 $mode090 'CI090_MANIFEST_EXPIRY' }
                'malformed' { Receive-DF090Process $first090 $mode090 'WORKSPACE_INTEGER_REVIEW_HOLD' }
                default { Receive-DF090Process $first090 $mode090 }
            }
            if ((Get-FileHash -LiteralPath $grant090 -Algorithm SHA256).Hash -cne $grantPin090 -or
                @(Get-ChildItem -LiteralPath $child089 -Force).Count -ne 0 -or
                @(Get-ChildItem -LiteralPath $parent089 -Force).Count -ne 1) {
                throw 'HOLD: 090 effect, directory shape or grant drift.'
            }
            $records090[$mode090] = @{ identity=$identity090; grant_sha256=$grantPin090.ToLowerInvariant();
                exit=$first090.ExitCode }
        } finally {
            Clear-DF090Process $other090
            Clear-DF090Process $first090
            Remove-Item -LiteralPath $grant090,$pending090 -ErrorAction SilentlyContinue
        }
    }
    $afterIds090 = @(& $sealedPython -I -B -S $ci089Probe object-id $parent089
                    & $sealedPython -I -B -S $ci089Probe object-id $child089)
    if (($parents090 -join ';') -cne ($afterIds090 -join ';')) { throw 'HOLD: 090 native directory drift.' }
    $ci090Receipt = [ordered]@{ status='WINDOWS_NATIVE_PROCESS_ADMISSION_090_PASS'; candidate=$env:GITHUB_SHA;
        identity_source='credentialed-final-process-native-handle'; explicit_keep='WOULD_KEEP';
        no_result_no_stage=$true; same_session_nonce_replay_refused=$true;
        normal_default_stop_only=$true; retained_directory_ids=$parents090; tests=$records090 }
} finally {
    foreach ($handle090 in $directoryHandles090) { $handle090.Dispose() }
}
