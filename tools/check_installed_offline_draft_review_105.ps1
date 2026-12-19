param([Parameter(Mandatory)][string]$PythonExe,[Parameter(Mandatory)][string]$BundlePath,[Parameter(Mandatory)][string]$ExpectedBundleSha256,[Parameter(Mandatory)][string]$ExpectedInstallerSha256,[Parameter(Mandatory)][string]$PackageLabel)
$ErrorActionPreference = 'Stop'
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne 'refs/heads/work/w12-installed-offline-draft-review-105' -or
    $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$') { throw 'DF105_HOST_GUARD' }
$repository = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
if ((& git -C $repository rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF105_SOURCE' }
$driver = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'check_installed_offline_draft_review_105.py')
if ($PythonExe -notmatch '^[A-Za-z]:\\' -or [IO.Path]::GetFileName($PythonExe) -ine 'python.exe') { throw 'DF105_PYTHON' }
$python = Get-Item -LiteralPath $PythonExe
foreach ($item in @($driver,$python)) {
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF105_INPUT' }
}
$browserHelper=Get-Item -LiteralPath (Join-Path $repository 'tools\check_personal_cloud_workspace_preview.py')
if ($browserHelper.PSIsContainer -or ($browserHelper.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
    ((& git -C $repository hash-object --no-filters $browserHelper.FullName) -cne 'b6030871ed46b0b8a8118afd14ab0239a3629af6')) {
    throw 'DF105_BROWSER_HELPER_PIN'
}
$bundle = Get-Item -LiteralPath $BundlePath
$installer = Get-Item -LiteralPath (Join-Path $repository 'tools\bundle_installer.py')
if ($ExpectedBundleSha256 -cnotmatch '^[0-9a-f]{64}$' -or $bundle.PSIsContainer -or
    ($bundle.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $bundle.Length -gt 33554432 -or
    (Get-FileHash -LiteralPath $bundle.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedBundleSha256 -or
    $ExpectedInstallerSha256 -cnotmatch '^[0-9a-f]{64}$' -or
    ($installer.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
    (Get-FileHash -LiteralPath $installer.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedInstallerSha256) {
    throw 'DF105_PACKAGE_PIN'
}
$checkoutAcl=$null
# Native disposable-account and isolated-profile primitives derived from the fixed 094 witness.
$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$users = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$runner = [Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]::new($runner)).IsInRole($admin)) {
    throw 'DF105_ORDINARY_ACCOUNT_PROVISION_HOLD'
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
        throw 'DF105_TEMP_SID_PROVISION_HOLD'
    }
    $phase = 'profile'
    $usersRoot = Get-Item -LiteralPath (Join-Path ($env:SystemDrive + '\') 'Users')
    if (!$usersRoot.PSIsContainer -or ($usersRoot.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'DF105_PROFILE_ROOT'
    }
    $plannedProfile = Join-Path $usersRoot.FullName $userName
    $filter = "SID = '$($account.SID.Value)'"
    if ((Test-Path -LiteralPath $plannedProfile) -or
        @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
        throw 'DF105_PREEXISTING_PROFILE'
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
    [IO.File]::Copy($bundle.FullName,(Join-Path $inputs 'candidate.zip'),$false)
    [IO.File]::Copy($installer.FullName,(Join-Path $inputs 'bundle_installer.py'),$false)
    [IO.File]::Copy($browserHelper.FullName,(Join-Path $inputs 'check_personal_cloud_workspace_preview.py'),$false)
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
    $start.Environment['PATH']=Join-Path $env:SystemRoot 'System32'
    foreach ($name in @('TEMP','TMP','APPDATA','LOCALAPPDATA','USERPROFILE')) { $start.Environment[$name]=$local }
    $launchArgs=@('-I','-B','-S',$candidateDriver,
                  '--installer',(Join-Path $inputs 'bundle_installer.py'),
                  '--bundle',(Join-Path $inputs 'candidate.zip'),
                  '--sha256',$ExpectedBundleSha256,
                  '--installer-sha256',$ExpectedInstallerSha256,
                  '--package-label',$PackageLabel,
                  '--candidate-commit',$env:GITHUB_SHA,
                  '--scratch',$scratch,
                  '--checkout-probe',(Join-Path $repository 'preview\launch.py'))
    foreach ($arg in $launchArgs) { $start.ArgumentList.Add($arg) }
    if ((($launchArgs | ForEach-Object {$_.Length+3}) | Measure-Object -Sum).Sum + $python.FullName.Length -gt 950) {
        throw 'DF105_SHORT_COMMAND'
    }
    $proc=[Diagnostics.Process]::new()
    $proc.StartInfo=$start
    if (!$proc.Start()) { $proc.Dispose(); throw 'DF105_START' }
    $procs.Add([pscustomobject]@{P=$proc})
    $proc.StandardInput.Close()
    $pendingOut=$proc.StandardOutput.ReadToEndAsync()
    $pendingErr=$proc.StandardError.ReadToEndAsync()
    if (!$proc.WaitForExit(250000) -or !$pendingOut.Wait(10000) -or !$pendingErr.Wait(10000)) { throw 'DF105_EXEC_TIMEOUT' }
    $out=$pendingOut.GetAwaiter().GetResult()
    $err=$pendingErr.GetAwaiter().GetResult().TrimEnd()
    if ($err -cmatch '\ADF105_HOLD:[A-Z0-9_]{1,60}:[A-Za-z0-9_]{1,60}:[A-Z0-9_]{1,65}:[0-9]{1,10}\z') {
        $script:reason=$err
    }
    if ($proc.ExitCode -ne 0 -or $err -or !$out -or $out.Length -gt 4096) { throw 'DF105_ORDINARY_EXIT' }
    $row=ConvertFrom-Json -InputObject $out -AsHashtable
    if ($row.status -cne 'DF105_INSTALLED_OFFLINE_DRAFT_REVIEW_PASS' -or $row.source_free -ne $true -or
        $row.ordinary -ne $true -or $row.external_verify_before_run -ne $true -or
        $row.browser -cne 'WINDOWS_FIREFOX_REAL_PAIR_AND_STOP' -or
        $row.workspace_observed_unchanged -ne $true -or $row.bundle_sha256 -cne $ExpectedBundleSha256 -or
        $row.installer_sha256 -cne $ExpectedInstallerSha256) { throw 'DF105_ORDINARY_RESULT' }
    $report=ConvertTo-Json -InputObject $row -Compress
    $passed=$true
} catch {
    $failure=$_.Exception
    if ($script:reason -ceq 'NONE' -and $failure.Message -cmatch '\ADF105_[A-Z0-9_]{1,90}\z') {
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
                if (!$handle.P.WaitForExit(10000)) { throw 'DF105_STOP_CLEANUP' }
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
                if (Test-Path -LiteralPath $expectedProfile) { throw 'DF105_UNOWNED_PROFILE' }
            } else {
                if ($matchesProfile.Count -ne 1 -or $matchesProfile[0].SID -cne $account.SID.Value -or
                    $matchesProfile[0].Special -ne $false -or $matchesProfile[0].Loaded -ne $false -or
                    $matchesProfile[0].LocalPath -ine $expectedProfile) { throw 'DF105_AMBIGUOUS_PROFILE' }
                $profile = Get-Item -LiteralPath $expectedProfile -Force
                if (!$profile.PSIsContainer -or ($profile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                    throw 'DF105_UNSAFE_PROFILE'
                }
                Remove-CimInstance -InputObject $matchesProfile[0] -OperationTimeoutSec 4
                if ((Test-Path -LiteralPath $expectedProfile) -or
                    @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
                    throw 'DF105_PROFILE_CLEANUP'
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
if (!$cleanupOk) { throw 'DF105_CLEANUP_HOLD' }
if (!$passed) { throw ('DF105_HOLD:'+$phase+':'+$failureCode+':'+$reason) }
Write-Output "DF105_NATIVE_WINDOWS $report"
