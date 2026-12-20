# Derived from the pinned ordinary-account witness 120, only the v3 path remains.
param([Parameter(Mandatory)][string]$PythonExe,[Parameter(Mandatory)][string]$Stage)
$ErrorActionPreference='Stop'
$targetRef='refs/heads/work/w09-private-v3-once'
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne $targetRef -or $env:GITHUB_RUN_ATTEMPT -cne '1' -or
    $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$') { throw 'DF120_HOST_GUARD' }
$repository = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
if ((& git -C $repository rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF120_SOURCE' }
$pinPath=Join-Path $PSScriptRoot 'v3-pins.json'
if ((Get-FileHash -LiteralPath $pinPath).Hash -ne '64d610ff7749ffa498b2fd8245ab74f6fc881e9527bd4a82a13d45a6ab191643') { throw 'DF3_PINS' }
$cfg=Get-Content -LiteralPath $pinPath -Raw | ConvertFrom-Json -AsHashtable
function Assert-ExactFile([string]$Path,[hashtable]$Expected) {
    $item=Get-Item -LiteralPath $Path -Force
    if (!$Expected -or $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        $item.Length -ne $Expected.bytes -or (Get-FileHash -LiteralPath $Path).Hash -ne $Expected.sha256) {
        throw 'DF3_FILE'
    }
}
if ($PythonExe -notmatch '^[A-Za-z]:\\' -or [IO.Path]::GetFileName($PythonExe) -ine 'python.exe') { throw 'DF120_PYTHON' }
$python = Get-Item -LiteralPath $PythonExe
$ExpectedCompanionEntrySha256=$cfg.outputs['stage/private_read_companion_141.py'].sha256
$ExpectedCompanionAssetsSha256=$cfg.outputs['df-v3-assets.zip'].sha256
$files=@{}
foreach ($key in $cfg.witness.Keys) {
    $leaf=if ($key -ceq 'check_hosted_v3.py') {'witness.py'} else {$key}
    $files[$leaf]=@((Join-Path $PSScriptRoot $key),$cfg.witness[$key])
}
$files['candidate.zip']=@((Join-Path $Stage 'product.zip'),$cfg.outputs['product.zip'])
$files['private_read_companion_141.py']=@((Join-Path $Stage 'stage/private_read_companion_141.py'),$cfg.outputs['stage/private_read_companion_141.py'])
$files['companion-assets.zip']=@((Join-Path $Stage 'df-v3-assets.zip'),$cfg.outputs['df-v3-assets.zip'])
if ($files.Count -ne 9) { throw 'DF3_COUNT' }
foreach ($pair in $files.Values) { Assert-ExactFile $pair[0] $pair[1] }
$checkoutAcl=$null
$checkoutBefore=$null
$accountSid=$null
$sections=[Security.AccessControl.AccessControlSections]'Owner, Group, Access'
# Native disposable-account and isolated-profile primitives derived from the fixed 094 witness.
$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$users = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$runner = [Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]::new($runner)).IsInRole($admin)) {
    throw 'DF120_ORDINARY_ACCOUNT_PROVISION_HOLD'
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
    $accountSid=$account.SID.Value
    if (!(Get-LocalGroupMember -SID $users | Where-Object { $_.SID.Value -eq $account.SID.Value })) {
        Add-LocalGroupMember -SID $users -Member $account
    }
    if ($account.SID.Value -cnotmatch '^S-1-5-21(?:-\d+){4}$' -or
        (Get-LocalGroupMember -SID $admin | Where-Object { $_.SID.Value -eq $account.SID.Value })) {
        throw 'DF120_TEMP_SID_PROVISION_HOLD'
    }
    $phase = 'profile'
    $usersRoot = Get-Item -LiteralPath (Join-Path ($env:SystemDrive + '\') 'Users')
    if (!$usersRoot.PSIsContainer -or ($usersRoot.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'DF120_PROFILE_ROOT'
    }
    $plannedProfile = Join-Path $usersRoot.FullName $userName
    $filter = "SID = '$($account.SID.Value)'"
    if ((Test-Path -LiteralPath $plannedProfile) -or
        @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
        throw 'DF120_PREEXISTING_PROFILE'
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
    foreach ($key in $files.Keys) {
        $pair=$files[$key]
        $dest=Join-Path $inputs $key
        [IO.File]::Copy($pair[0],$dest,$false)
        Assert-ExactFile $dest $pair[1]
    }
    if (@(Get-ChildItem -LiteralPath $inputs -Force).Count -ne 9) { throw 'DF3_COUNT' }
    $checkoutAcl=Get-Acl -LiteralPath $repository -ErrorAction Stop
    $checkoutBefore=$checkoutAcl.GetSecurityDescriptorSddlForm($sections)
    if ([string]::IsNullOrWhiteSpace($checkoutBefore)) { throw 'DF3_ACL_SNAPSHOT' }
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
    # Both supervisor (cwd scratch) and child (cwd inputs) resolve these sibling paths identically.
        $launchArgs=@('-I','-B','-S','..\inputs\witness.py',
            '--installer','..\inputs\bundle_installer.py',
            '--product-archive','..\inputs\candidate.zip',
            '--assets','..\inputs\companion-assets.zip',
            '--entry','..\inputs\private_read_companion_141.py','--scratch','..\scratch',
            '--checkout-probe',(Join-Path $repository 'preview\launch.py'),
            '--entry-sha256',$ExpectedCompanionEntrySha256,'--assets-sha256',$ExpectedCompanionAssetsSha256)
    foreach ($arg in $launchArgs) { $start.ArgumentList.Add($arg) }
    if ((($launchArgs | ForEach-Object {$_.Length+3}) | Measure-Object -Sum).Sum + $python.FullName.Length -gt 950) {
        throw 'DF120_SHORT_COMMAND'
    }
    $proc=[Diagnostics.Process]::new()
    $proc.StartInfo=$start
    if (!$proc.Start()) { $proc.Dispose(); throw 'DF120_START' }
    $procs.Add([pscustomobject]@{P=$proc})
    $proc.StandardInput.Close()
    $pendingOut=$proc.StandardOutput.ReadToEndAsync()
    $pendingErr=$proc.StandardError.ReadToEndAsync()
    if (!$proc.WaitForExit(640000) -or !$pendingOut.Wait(10000) -or !$pendingErr.Wait(10000)) { throw 'DF120_EXEC_TIMEOUT' }
    $out=$pendingOut.GetAwaiter().GetResult()
    $err=$pendingErr.GetAwaiter().GetResult()
    if ($proc.ExitCode -ne 0 -or $err.Length -ne 0 -or $out -cnotmatch '\ASYNTHETIC_SDK_OK\r?\n\z') {
        throw 'DF120_ORDINARY_EXIT'
    }
    $passed=$true
} catch {
    $failure=$_.Exception
    if ($script:reason -ceq 'NONE' -and $failure.Message -cmatch '\ADF120_[A-Z0-9_]{1,90}\z') {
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
                if (!$handle.P.WaitForExit(10000)) { throw 'DF120_STOP_CLEANUP' }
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
                if (Test-Path -LiteralPath $expectedProfile) { throw 'DF120_UNOWNED_PROFILE' }
            } else {
                if ($matchesProfile.Count -ne 1 -or $matchesProfile[0].SID -cne $account.SID.Value -or
                    $matchesProfile[0].Special -ne $false -or $matchesProfile[0].Loaded -ne $false -or
                    $matchesProfile[0].LocalPath -ine $expectedProfile) { throw 'DF120_AMBIGUOUS_PROFILE' }
                $profile = Get-Item -LiteralPath $expectedProfile -Force
                if (!$profile.PSIsContainer -or ($profile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                    throw 'DF120_UNSAFE_PROFILE'
                }
                Remove-CimInstance -InputObject $matchesProfile[0] -OperationTimeoutSec 4
                if ((Test-Path -LiteralPath $expectedProfile) -or
                    @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
                    throw 'DF120_PROFILE_CLEANUP'
                }
            }
        } catch { $cleanupOk = $false }
    }
    if ($null -ne $account) {
        try { Remove-LocalUser -SID $account.SID } catch { $cleanupOk = $false }
    }
    if ($fixtureCreated) {
        try {
            $top=Get-Item -LiteralPath $root -Force
            if (!$top.PSIsContainer -or ($top.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                $top.FullName -ine (Join-Path ($env:SystemDrive + '\') ('dfci-' + $nonce))) { throw 'DF3_SCOPE' }
            [IO.Directory]::Delete($top.FullName,$true)
            if (Test-Path -LiteralPath $root) { throw 'DF3_REMAINS' }
        } catch { $cleanupOk=$false }
    }
    # Read the actual state again after restoration and disposal. Never log identities.
    if ($null -ne $checkoutAcl) {
        try {
            $observedAcl=Get-Acl -LiteralPath $repository -ErrorAction Stop
            $after=$observedAcl.GetSecurityDescriptorSddlForm($sections)
            if ([string]::IsNullOrWhiteSpace($checkoutBefore) -or
                ![string]::Equals($checkoutBefore,$after,[StringComparison]::Ordinal)) {
                throw 'DF3_ACL_READBACK'
            }
        } catch { $cleanupOk=$false }
    } elseif ($passed) { $cleanupOk=$false }
    if ($null -ne $account) {
        try {
            if ($accountSid -cnotmatch '^S-1-5-21(?:-\d+){4}$' -or
                $accountSid -cne $account.SID.Value) { throw 'DF3_SID_GUARD' }
            $usersNow=@(Get-LocalUser -ErrorAction Stop)
            if (!$usersNow.Count -or @($usersNow | Where-Object {
                $_.SID.Value -ceq $accountSid -or $_.Name -ieq $userName
            }).Count -ne 0) { throw 'DF3_ACCOUNT_REMAINS' }
            $remaining=@(Get-CimInstance -ClassName Win32_UserProfile -Filter "SID = '$accountSid'" -OperationTimeoutSec 4 -ErrorAction Stop)
            if ($remaining.Count -ne 0 -or !$expectedProfile -or
                (Test-Path -LiteralPath $expectedProfile -ErrorAction Stop)) { throw 'DF3_PROFILE_REMAINS' }
        } catch { $cleanupOk=$false }
    } elseif ($passed) { $cleanupOk=$false }
    [Array]::Clear($random,0,$random.Length)
    $secret.Dispose()
    $runner.Dispose()
}
if (!$cleanupOk) { throw 'DF3_CLEANUP' }
if (!$passed) { throw 'DF3_PRIMARY' }
Write-Output 'DF3_ORDINARY_CLEAN'
