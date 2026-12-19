param([Parameter(Mandatory)][string]$PythonExe)
$ErrorActionPreference = 'Stop'
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or
    $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_EVENT_NAME -cne 'push' -or
    $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne 'refs/heads/work/w14-current-kit-first-selected-verdict-094' -or
    $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$' -or $env:DF_O_T -cne $env:GITHUB_SHA -or
    $env:DF_O_P -cne '1a109aea00d607fe49f98037220326a06335f579' -or
    $env:DF_O_OUTER -cnotmatch '^[0-9a-f]{64}$' -or $env:DF_O_GUIDE -cnotmatch '^[0-9a-f]{64}$' -or
    $env:DF_O_BYTES -cnotmatch '^[1-9][0-9]{0,6}$' -or [int]$env:DF_O_BYTES -ge 1572864) {
    throw 'W14_094_TRUSTED_HOSTED_RUN_REQUIRED'
}

$base = Join-Path $env:RUNNER_TEMP 'df094'
$staged = Join-Path $base 'recipient'
$formerSource = Join-Path $base 'source'
$formerBuild = Join-Path $base 'production'
$kitName = 'distillflow-0.79.0-kit.zip'
$driverName = 'check_personal_cloud_current_kit_094.py'
$kit = Get-Item -LiteralPath (Join-Path $staged $kitName)
$driver = Get-Item -LiteralPath (Join-Path $staged $driverName)
if ($PSScriptRoot -ine $base -or (Test-Path -LiteralPath $formerSource) -or
    (Test-Path -LiteralPath $formerBuild) -or @(Get-ChildItem -Force -LiteralPath $env:GITHUB_WORKSPACE).Count -ne 0 -or
    @(Get-ChildItem -Force -LiteralPath $staged).Count -ne 2 -or
    $kit.PSIsContainer -or $driver.PSIsContainer -or
    (($kit.Attributes -bor $driver.Attributes) -band [IO.FileAttributes]::ReparsePoint) -or
    $kit.Length -ne [int]$env:DF_O_BYTES -or
    (Get-FileHash -LiteralPath $kit.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $env:DF_O_OUTER) {
    throw 'W14_094_STAGING_OR_DELETION_NOT_PROVED'
}
if ($PythonExe -notmatch '^[A-Za-z]:\\' -or [IO.Path]::GetFileName($PythonExe) -ine 'python.exe') {
    throw 'W14_094_PYTHON_PATH'
}
$python = Get-Item -LiteralPath $PythonExe
if ($python.PSIsContainer -or ($python.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'W14_094_PYTHON_PATH'
}

# Reuse the 076 credentialed standard-user topology with one disposable SID,
# a clean profile, read-only staged inputs, a separate writable work directory,
# and no tokens, checkout, build directory, or other witness scripts in the child.
$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$users = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$runner = [Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]::new($runner)).IsInRole($admin)) {
    throw 'W14_094_ORDINARY_ACCOUNT_PROVISION_HOLD'
}
$secret = [Security.SecureString]::new()
$random = [byte[]]::new(40)
$nonce = [guid]::NewGuid().ToString('N')
$userName = 'dfci-' + $nonce.Substring(0, 14)
$root = Join-Path ($env:SystemDrive + '\') ('dfci-' + $nonce)
$account = $null
$child = $null
$started = $false
$fixtureCreated = $false
$expectedProfile = $null
$cleanupOk = $true
$phase = 'account'
$passed = $false
$report = $null
$failureCode = 'UNCLASSIFIED'

function Set-PrivateDirectory([string]$Path, [string]$OrdinaryRights,
                              [Security.AccessControl.InheritanceFlags]$Inherit) {
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetOwner($runner.User)
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($sid in @($admin, $system, $runner.User)) {
        $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid, 'FullControl', $Inherit, 'None', 'Allow'))
    }
    $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($account.SID, $OrdinaryRights, $Inherit, 'None', 'Allow'))
    Set-Acl -LiteralPath $Path -AclObject $acl
}

try {
    [Security.Cryptography.RandomNumberGenerator]::Fill($random)
    $alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    foreach ($ch in 'Aa7!'.ToCharArray()) { $secret.AppendChar($ch) }
    foreach ($b in $random) { $secret.AppendChar($alphabet[$b % $alphabet.Length]) }
    [Array]::Clear($random, 0, $random.Length)
    $secret.MakeReadOnly()
    $account = New-LocalUser -Name $userName -Password $secret -Description 'Disposable DistillFlow CI witness' -AccountExpires ((Get-Date).AddHours(1))
    if (!(Get-LocalGroupMember -SID $users | Where-Object { $_.SID.Value -eq $account.SID.Value })) {
        Add-LocalGroupMember -SID $users -Member $account
    }
    if ($account.SID.Value -cnotmatch '^S-1-5-21(?:-\d+){4}$' -or
        (Get-LocalGroupMember -SID $admin | Where-Object { $_.SID.Value -eq $account.SID.Value })) {
        throw 'W14_094_TEMP_SID_PROVISION_HOLD'
    }
    $phase = 'profile'
    $usersRoot = Get-Item -LiteralPath (Join-Path ($env:SystemDrive + '\') 'Users')
    if (!$usersRoot.PSIsContainer -or ($usersRoot.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'W14_094_PROFILE_ROOT'
    }
    $plannedProfile = Join-Path $usersRoot.FullName $userName
    $filter = "SID = '$($account.SID.Value)'"
    if ((Test-Path -LiteralPath $plannedProfile) -or
        @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
        throw 'W14_094_PREEXISTING_PROFILE'
    }
    $expectedProfile = $plannedProfile
    $phase = 'fixture'
    $null = New-Item -Path $root -ItemType Directory
    $fixtureCreated = $true
    $inputs = Join-Path $root 'inputs'
    $scratch = Join-Path $root 'scratch'
    $work = Join-Path $scratch 'work'
    $local = Join-Path $root 'local'
    $null = New-Item -Path @($inputs, $scratch, $local) -ItemType Directory
    $inherit = [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
    Set-PrivateDirectory $root 'ReadAndExecute' 'None'
    Set-PrivateDirectory $inputs 'ReadAndExecute' $inherit
    Set-PrivateDirectory $scratch 'Modify' $inherit
    Set-PrivateDirectory $local 'Modify' $inherit
    [IO.File]::Copy($kit.FullName, (Join-Path $inputs $kitName), $false)
    [IO.File]::Copy($driver.FullName, (Join-Path $inputs $driverName), $false)

    $phase = 'credentialed-config'
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $python.FullName
    $start.UseShellExecute = $false
    $start.LoadUserProfile = $true
    $start.UserName = $userName
    $start.Domain = $env:COMPUTERNAME
    $start.Password = $secret
    $start.WorkingDirectory = $scratch
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.RedirectStandardInput = $true
    $phase = 'credentialed-env'
    $start.Environment.Clear()
    $start.Environment['SystemRoot'] = $env:SystemRoot
    $start.Environment['WINDIR'] = $env:SystemRoot
    $start.Environment['SystemDrive'] = $env:SystemDrive
    $start.Environment['PATH'] = Join-Path $env:SystemRoot 'System32'
    foreach ($key in @('TEMP', 'TMP', 'APPDATA', 'LOCALAPPDATA', 'USERPROFILE')) { $start.Environment[$key] = $local }
    $phase = 'credentialed-argv'
    # CreateProcessWithLogonW has a shorter command-line limit than CreateProcessW.
    # Carry only fixed witness arguments in the fresh, cleared child environment;
    # the bootstrap consumes and removes them before invoking any test or product.
    $witnessArgs = @($work, (Join-Path $inputs $driverName),
                     '--kit', (Join-Path $inputs $kitName), '--python', $python.FullName, '--workdir', $work,
                     '--outer-sha256', $env:DF_O_OUTER, '--guide-sha256', $env:DF_O_GUIDE, '--kit-source-commit', $env:DF_O_T,
                     '--expected-windows-sid', $account.SID.Value,
                     '--absent-anchor', $formerSource, '--absent-anchor', $formerBuild,
                     '--absent-probe', (Join-Path $formerSource 'tools\bundle_installer.py'),
                     '--absent-probe', (Join-Path $formerBuild $kitName))
    $launchRecord = ConvertTo-Json -InputObject $witnessArgs -Compress
    if (!$launchRecord -or $launchRecord.Length -gt 8192) { throw 'W14_094_LAUNCH_RECORD_BOUND' }
    $start.Environment['DF094_WITNESS_ARGV'] = $launchRecord
    $bootstrap = 'import json, os, runpy, sys; a = json.loads(os.environ.pop("DF094_WITNESS_ARGV")); p = a[0]; os.mkdir(p); os.chdir(p); sys.argv = a[1:]; print("DF094_PROGRESS_BOOT", file=sys.stderr, flush=True); runpy.run_path(sys.argv[0], run_name="__main__")'
    if (($python.FullName.Length + $bootstrap.Length + 32) -gt 900) { throw 'W14_094_LAUNCH_COMMAND_BOUND' }
    foreach ($argument in @('-I', '-B', '-S', '-c', $bootstrap)) {
        $start.ArgumentList.Add($argument)
    }
    $phase = 'credentialed-start'
    $child = [Diagnostics.Process]::new()
    $child.StartInfo = $start
    $started = $child.Start()
    if (!$started) { throw 'W14_094_CREDENTIAL_START' }
    $phase = 'credentialed-pipes'
    $child.StandardInput.Close()
    $stdout = $child.StandardOutput.ReadToEndAsync()
    $stderr = $child.StandardError.ReadToEndAsync()
    $phase = 'credentialed-child-wait'
    if (!$child.WaitForExit(300000)) { throw 'W14_094_CHILD_TIMEOUT' }
    $phase = 'credentialed-pipe-wait'
    if (!$stdout.Wait(10000) -or !$stderr.Wait(10000)) { throw 'W14_094_PIPE_TIMEOUT' }
    $phase = 'credentialed-decode'
    $report = $stdout.GetAwaiter().GetResult().Trim()
    $reason = $stderr.GetAwaiter().GetResult().Trim()
    if ($child.ExitCode -ne 0) {
        $phase = 'credentialed-child-exit-' + [string]$child.ExitCode
        $safeProgress = @('DF094_PROGRESS_BOOT', 'DF094_PROGRESS_MAIN', 'DF094_PROGRESS_IDENTITY',
                          'DF094_PROGRESS_INSTALL', 'DF094_PROGRESS_DOCTOR', 'DF094_PROGRESS_DRAFT',
                          'DF094_PROGRESS_EVALUATE', 'DF094_PROGRESS_READBACK', 'DF094_PROGRESS_REPORT')
        $lines = @($reason -split '\r?\n')
        $hold = @($lines | Where-Object { $_ -cmatch '\AW14_094_KIT_SELECTED_VERDICT_HOLD:[A-Z0-9_]{1,64}\z' })
        $seenProgress = @($lines | Where-Object { $_ -cin $safeProgress })
        if ($hold.Count -eq 1) {
            $phase = $hold[0]
        } elseif ($reason -match '(?m)^(TypeError|AttributeError|NameError|ModuleNotFoundError|ImportError|PermissionError|FileNotFoundError|OSError|KeyError|ValueError|RuntimeError|AssertionError|OverflowError|UnicodeEncodeError|UnicodeDecodeError|SyntaxError|TimeoutExpired|KeyboardInterrupt|Fatal Python error):') {
            $phase += '-' + $Matches[1].Replace(' ', '_')
        }
        if ($seenProgress.Count) { $phase += '-' + $seenProgress[-1] }
        $phase += '-out' + [string]$report.Length + '-err' + [string]$reason.Length
        throw 'W14_094_CHILD_NOT_VERIFIED'
    }
    if ($report.Length -gt 4096 -or $report -cnotmatch '\AW14_094_KIT_SELECTED_VERDICT_PASS \{[A-Za-z0-9_",:{}.-]+\}\z') {
        $phase = 'credentialed-invalid-report-length-' + [string]$report.Length
        if ($report.StartsWith('W14_094_KIT_SELECTED_VERDICT_PASS ', [StringComparison]::Ordinal)) {
            $phase += '-marked'
        }
        throw 'W14_094_CHILD_NOT_VERIFIED'
    }
    $passed = $true
} catch {
    # Emit only known exception kinds and numbers, never messages, paths or stderr.
    $failure = $_.Exception
    $known = @('Win32Exception', 'ArgumentException', 'ArgumentNullException',
               'InvalidOperationException', 'UnauthorizedAccessException', 'IOException',
               'DirectoryNotFoundException', 'FileNotFoundException', 'RuntimeException',
               'MethodInvocationException', 'SetValueInvocationException', 'PropertyNotFoundException',
               'ParameterBindingException', 'NotSupportedException')
    for ($depth = 0; $null -ne $failure -and $depth -lt 8; $depth++) {
        $kind = $failure.GetType().Name
        if ($kind -cin $known) {
            $failureCode = '{0}:0x{1:X8}' -f $kind, [int]$failure.HResult
            if ($failure -is [ComponentModel.Win32Exception]) {
                $failureCode += ':WIN32=' + [string]$failure.NativeErrorCode
                break
            }
        }
        $failure = $failure.InnerException
    }
} finally {
    try {
        if ($started -and !$child.HasExited) {
            $child.Kill($true)
            if (!$child.WaitForExit(10000)) { throw 'W14_094_PROCESS_CLEANUP' }
        }
    } catch { $cleanupOk = $false }
    if ($null -ne $child) { $child.Dispose() }
    if ($null -ne $expectedProfile -and $null -ne $account) {
        try {
            for ($i = 1; $i -le 5; $i++) {
                $matchesProfile = @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4)
                if ($matchesProfile.Count -ne 1 -or !$matchesProfile[0].Loaded) { break }
                Start-Sleep -Milliseconds 400
            }
            if ($matchesProfile.Count -eq 0) {
                if (Test-Path -LiteralPath $expectedProfile) { throw 'W14_094_UNOWNED_PROFILE' }
            } else {
                if ($matchesProfile.Count -ne 1 -or $matchesProfile[0].SID -cne $account.SID.Value -or
                    $matchesProfile[0].Special -ne $false -or $matchesProfile[0].Loaded -ne $false -or
                    $matchesProfile[0].LocalPath -ine $expectedProfile) { throw 'W14_094_AMBIGUOUS_PROFILE' }
                $profile = Get-Item -LiteralPath $expectedProfile -Force
                if (!$profile.PSIsContainer -or ($profile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                    throw 'W14_094_UNSAFE_PROFILE'
                }
                Remove-CimInstance -InputObject $matchesProfile[0] -OperationTimeoutSec 4
                if ((Test-Path -LiteralPath $expectedProfile) -or
                    @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
                    throw 'W14_094_PROFILE_CLEANUP'
                }
            }
        } catch { $cleanupOk = $false }
    }
    if ($null -ne $account) {
        try { Remove-LocalUser -SID $account.SID } catch { $cleanupOk = $false }
    }
    if ($fixtureCreated) {
        try { [IO.Directory]::Delete($root, $true) } catch { $cleanupOk = $false }
    }
    try { [IO.Directory]::Delete($base, $true) } catch { $cleanupOk = $false }
    [Array]::Clear($random, 0, $random.Length)
    $secret.Dispose()
    $runner.Dispose()
}
if (!$cleanupOk) { throw 'W14_094_WINDOWS_CLEANUP_HOLD' }
if (!$passed) { throw "W14_094_WINDOWS_CONSUMER_HOLD:${phase}:$failureCode" }
Write-Output $report
