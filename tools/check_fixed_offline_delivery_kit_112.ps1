param([Parameter(Mandatory)][string]$PythonExe,[Parameter(Mandatory)][string]$KitPath,[Parameter(Mandatory)][string]$ExpectedOuterSha256,[Parameter(Mandatory)][string]$ExpectedInnerSha256,[Parameter(Mandatory)][string]$ExpectedInstallerSha256)
$ErrorActionPreference = 'Stop'
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cnotin @('refs/heads/work/w14-fixed-offline-delivery-kit-112', 'refs/heads/work/w09-model-first-local-continuation-witness-113','refs/heads/work/w09-one-synthetic-model-handoff-116') -or
    $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$') { throw 'DF112_HOST_GUARD' }
$handoff116=$env:GITHUB_REF -ceq 'refs/heads/work/w09-one-synthetic-model-handoff-116'
if (($handoff116 -and $env:DF116_APPROVED_CHANNEL -cne 'ONE_PUBLIC_SYNTHETIC_OUTPUT') -or
    (!$handoff116 -and $env:DF116_APPROVED_CHANNEL)) { throw 'DF112_APPROVED_CHANNEL' }
$approvedPayload=$null
$repository = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
if ((& git -C $repository rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF112_SOURCE' }
$driver = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'check_fixed_offline_delivery_kit_112.py')
if ($PythonExe -notmatch '^[A-Za-z]:\\' -or [IO.Path]::GetFileName($PythonExe) -ine 'python.exe') { throw 'DF112_PYTHON' }
$python = Get-Item -LiteralPath $PythonExe
foreach ($item in @($driver,$python)) {
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF112_INPUT' }
}
$kit = Get-Item -LiteralPath $KitPath
if ($ExpectedOuterSha256 -cnotmatch '^[0-9a-f]{64}$' -or $kit.PSIsContainer -or
    ($kit.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $kit.Length -gt 35651584 -or
    (Get-FileHash -LiteralPath $kit.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedOuterSha256 -or
    $ExpectedInnerSha256 -cne '37dcd5c043e1a1203ab12f0143ff02dfd42e9e5e387f665ecc1e2bb0ca0db455' -or
    $ExpectedInstallerSha256 -cne '6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba') {
    throw 'DF112_KIT_EXTERNAL_PINS'
}
$checkoutAcl=$null
# Native disposable-account and isolated-profile primitives derived from the fixed 094 witness.
$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$users = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$runner = [Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]::new($runner)).IsInRole($admin)) {
    throw 'DF112_ORDINARY_ACCOUNT_PROVISION_HOLD'
}
$secret = [Security.SecureString]::new()
$random = [byte[]]::new(40)
$nonce = [guid]::NewGuid().ToString('N')
$userName = 'dfci-' + $nonce.Substring(0, 14)
$root = Join-Path ($env:SystemDrive + '\') ('dfci-' + $nonce)
$account = $null
$procs = [Collections.Generic.List[object]]::new()
$reason = 'NONE'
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
    if ($OrdinaryRights) { $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($account.SID, $OrdinaryRights, $Inherit, 'None', 'Allow')) }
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
        throw 'DF112_TEMP_SID_PROVISION_HOLD'
    }
    $phase = 'profile'
    $usersRoot = Get-Item -LiteralPath (Join-Path ($env:SystemDrive + '\') 'Users')
    if (!$usersRoot.PSIsContainer -or ($usersRoot.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'DF112_PROFILE_ROOT'
    }
    $plannedProfile = Join-Path $usersRoot.FullName $userName
    $filter = "SID = '$($account.SID.Value)'"
    if ((Test-Path -LiteralPath $plannedProfile) -or
        @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
        throw 'DF112_PREEXISTING_PROFILE'
    }
    $expectedProfile = $plannedProfile
    $phase = 'fixture'
    $null=New-Item -Path $root -ItemType Directory
    $fixtureCreated=$true
    $inputs=Join-Path $root 'inputs'
    $scratch=Join-Path $root 'scratch'
    $local=Join-Path $root 'local'
    Set-PrivateDirectory $root 'ReadAndExecute' 'None'
    $null=New-Item -Path @($inputs,$scratch,$local) -ItemType Directory
    $inherit=[Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
    Set-PrivateDirectory $inputs 'ReadAndExecute' $inherit
    Set-PrivateDirectory $scratch 'Modify' $inherit
    Set-PrivateDirectory $local 'Modify' $inherit
    $candidateDriver=Join-Path $inputs 'witness.py'
    [IO.File]::Copy($driver.FullName,$candidateDriver,$false)
    [IO.File]::Copy($kit.FullName,(Join-Path $inputs 'offline-kit.zip'),$false)
    $checkoutAcl=Get-Acl -LiteralPath $repository
    Set-PrivateDirectory $repository '' $inherit

    $phase='ordinary-verify'
    $start=[Diagnostics.ProcessStartInfo]::new()
    $start.FileName=$python.FullName
    $start.UseShellExecute=$false
    $start.WorkingDirectory=$scratch
    $start.RedirectStandardInput=$true
    $start.RedirectStandardOutput=$true
    $start.RedirectStandardError=$true
    $start.LoadUserProfile=$true
    $start.UserName=$userName
    $start.Domain=$env:COMPUTERNAME
    $start.Password=$secret
    $start.Environment.Clear()
    foreach ($name in @('SystemRoot','WINDIR','SystemDrive','GITHUB_ACTIONS','RUNNER_ENVIRONMENT','GITHUB_REPOSITORY','GITHUB_EVENT_NAME','GITHUB_REF','GITHUB_SHA')) {
        $start.Environment[$name]=[Environment]::GetEnvironmentVariable($name)
    }
    if ($handoff116) { $start.Environment['DF116_APPROVED_CHANNEL']=$env:DF116_APPROVED_CHANNEL }
    $start.Environment['PATH']=Join-Path $env:SystemRoot 'System32'
    foreach ($name in @('TEMP','TMP','APPDATA','LOCALAPPDATA','USERPROFILE')) { $start.Environment[$name]=$local }
    $launchArgs=@('-I','-B','-S',$candidateDriver,
                  '--kit',(Join-Path $inputs 'offline-kit.zip'),
                  '--outer-sha256',$ExpectedOuterSha256,
                  '--inner-sha256',$ExpectedInnerSha256,
                  '--installer-sha256',$ExpectedInstallerSha256,
                  '--scratch',$scratch,
                  '--checkout-probe',(Join-Path $repository 'preview\launch.py'))
    foreach ($arg in $launchArgs) { $start.ArgumentList.Add($arg) }
    if ((($launchArgs | ForEach-Object {$_.Length+3}) | Measure-Object -Sum).Sum + $python.FullName.Length -gt 950) {
        throw 'DF112_SHORT_COMMAND'
    }
    $proc=[Diagnostics.Process]::new()
    $proc.StartInfo=$start
    if (!$proc.Start()) { $proc.Dispose(); throw 'DF112_START' }
    $procs.Add([pscustomobject]@{P=$proc})
    $proc.StandardInput.Close()
    $pendingOut=$proc.StandardOutput.ReadToEndAsync()
    $pendingErr=$proc.StandardError.ReadToEndAsync()
    if (!$proc.WaitForExit(200000) -or !$pendingOut.Wait(10000) -or !$pendingErr.Wait(10000)) { throw 'DF112_EXEC_TIMEOUT' }
    $out=$pendingOut.GetAwaiter().GetResult()
    $err=$pendingErr.GetAwaiter().GetResult().TrimEnd()
    if ($err -cmatch '\ADF112_HOLD:[A-Z0-9_]{1,60}:[A-Za-z0-9_]{1,60}:[A-Z0-9_]{1,65}:[0-9]{1,10}\z') {
        $script:reason=$err
    }
    if ($proc.ExitCode -ne 0 -or $err -or !$out -or $out.Length -gt 4096) { throw 'DF112_ORDINARY_EXIT' }
    $row=ConvertFrom-Json -InputObject $out -AsHashtable
    if ($row.status -cne 'DF112_FIXED_OFFLINE_KIT_WINDOWS_PASS' -or $row.source_free -ne $true -or
        $row.ordinary -ne $true -or $row.external_verify_before_run -ne $true -or
        $row.actual_guide_109_and_111 -ne $true -or $row.outer_sha256 -cne $ExpectedOuterSha256 -or
        $row.inner_sha256 -cne $ExpectedInnerSha256 -or
        $row.installer_sha256 -cne $ExpectedInstallerSha256) { throw 'DF112_ORDINARY_RESULT' }
    if ($env:GITHUB_REF -ceq 'refs/heads/work/w09-model-first-local-continuation-witness-113' -and
        ($row.continuation_projection_sha256 -cnotmatch '^[0-9a-f]{64}$' -or
         $row.continuation_fresh_deterministic_consumer -ne $true -or
         $row.continuation_derived_unperformed_step -ne $true -or
         $row.continuation_wrong_binding_refused -ne $true -or
         $row.continuation_actual_model_consumption -ne $false)) { throw 'DF112_CONTINUATION_RECEIPT' }
    if ($handoff116) {
        $p=$row.approved_handoff_116
        if ($p -isnot [System.Collections.IDictionary] -or $p.Count -ne 4 -or
            @($p.Keys | Where-Object { $_ -cnotin @('goal','constraints','candidate_version','local_verdict') }).Count -ne 0 -or
            $p.goal -isnot [string] -or $p.goal -cne 'Check that a ticket tally preserves blue-label arrival order, not just count.' -or
            $p.constraints -isnot [array] -or $p.constraints.Count -ne 1 -or
            $p.constraints[0] -isnot [string] -or $p.constraints[0] -cne 'Preserve the arrival order of blue labels and exclude red labels.' -or
            $p.candidate_version -isnot [string] -or $p.candidate_version -cne '0.89.0' -or
            $p.local_verdict -isnot [string] -or $p.local_verdict -cne 'LOCAL_CANDIDATE_MATCHED') { throw 'DF112_APPROVED_PAYLOAD' }
        $approvedPayload=ConvertTo-Json -InputObject $p -Compress -Depth 3
        $null=$row.Remove('approved_handoff_116')
    } elseif ($row.Contains('approved_handoff_116')) { throw 'DF112_UNSCOPED_PAYLOAD' }
    $report=ConvertTo-Json -InputObject $row -Compress
    $passed=$true
} catch {
    $failure=$_.Exception
    if ($script:reason -ceq 'NONE' -and $failure.Message -cmatch '\ADF112_[A-Z0-9_]{1,90}\z') {
        $script:reason=$failure.Message
    }
    $known=@('Win32Exception','ArgumentException','InvalidOperationException','UnauthorizedAccessException',
             'IOException','RuntimeException','MethodInvocationException','SetValueInvocationException','ParameterBindingException')
    for($i=0;$null -ne $failure -and $i -lt 8;$i++) {
        if ($failure.GetType().Name -cin $known) {
            $failureCode='{0}:0x{1:X8}' -f $failure.GetType().Name,[int]$failure.HResult
            if ($failure -is [ComponentModel.Win32Exception]) {
                $failureCode += ':WIN32=' + [string]$failure.NativeErrorCode
                break
            }
        }
        $failure=$failure.InnerException
    }
} finally {
    foreach ($handle in $procs) {
        try {
            if (!$handle.P.HasExited) {
                $handle.P.Kill($true)
                if (!$handle.P.WaitForExit(10000)) { throw 'DF112_STOP_CLEANUP' }
            }
        } catch { $cleanupOk=$false }
        $handle.P.Dispose()
    }
    if ($null -ne $checkoutAcl) { try { Set-Acl -LiteralPath $repository -AclObject $checkoutAcl } catch { $cleanupOk=$false } }
    if ($null -ne $expectedProfile -and $null -ne $account) {
        try {
            for ($i = 1; $i -le 5; $i++) {
                $matchesProfile = @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4)
                if ($matchesProfile.Count -ne 1 -or !$matchesProfile[0].Loaded) { break }
                Start-Sleep -Milliseconds 400
            }
            if ($matchesProfile.Count -eq 0) {
                if (Test-Path -LiteralPath $expectedProfile) { throw 'DF112_UNOWNED_PROFILE' }
            } else {
                if ($matchesProfile.Count -ne 1 -or $matchesProfile[0].SID -cne $account.SID.Value -or
                    $matchesProfile[0].Special -ne $false -or $matchesProfile[0].Loaded -ne $false -or
                    $matchesProfile[0].LocalPath -ine $expectedProfile) { throw 'DF112_AMBIGUOUS_PROFILE' }
                $profile = Get-Item -LiteralPath $expectedProfile -Force
                if (!$profile.PSIsContainer -or ($profile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                    throw 'DF112_UNSAFE_PROFILE'
                }
                Remove-CimInstance -InputObject $matchesProfile[0] -OperationTimeoutSec 4
                if ((Test-Path -LiteralPath $expectedProfile) -or
                    @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
                    throw 'DF112_PROFILE_CLEANUP'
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
    [Array]::Clear($random,0,$random.Length)
    $secret.Dispose()
    $runner.Dispose()
}
if (!$cleanupOk) { throw 'DF112_CLEANUP_HOLD' }
if (!$passed) { throw ('DF112_HOLD:'+$phase+':'+$failureCode+':'+$reason) }
if ($handoff116) {
    if (!$approvedPayload) { throw 'DF112_APPROVED_EMPTY' }
    Write-Output ('DF116_APPROVED_HANDOFF ' + $approvedPayload)
} else {
    Write-Output "DF112_NATIVE_WINDOWS $report"
}
