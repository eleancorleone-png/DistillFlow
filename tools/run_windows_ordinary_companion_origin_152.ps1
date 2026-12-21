[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$PythonExe,
    [Parameter(Mandatory)][string]$PackagePin,
    [Parameter(Mandatory)][string]$InstallerPin
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
if ($env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_ACTIONS -cne 'true' -or
    $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or $env:GITHUB_RUN_ATTEMPT -cne '1' -or
    $env:GITHUB_REF -cne 'refs/heads/work/w09-windows-ordinary-companion-origin-152') { throw 'DF152_HOST' }
$python=Get-Item -LiteralPath $PythonExe
$repository=(Get-Item -LiteralPath (Split-Path -Parent $PSScriptRoot)).FullName
$installer=Join-Path $PSScriptRoot 'bundle_installer.py'
$driver=Join-Path $PSScriptRoot 'check_windows_ordinary_companion_origin_152.py'
if ((Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant() -cne $InstallerPin) {
    throw 'DF152_INSTALLER_PIN'
}
$checkoutAcl=$null
$checkoutSddl=$null
$aclSections=[Security.AccessControl.AccessControlSections]'Access,Owner,Group'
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
$structuredHold = $false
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

    $build=Join-Path $root 'trusted-build'
    $null=New-Item -Path $build -ItemType Directory
    Set-PrivateDirectory $build '' $inherit
    $archive=Join-Path $build 'candidate.zip'
    & $python.FullName -I -B -S $driver --build $archive
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant() -cne $PackagePin) {
        throw 'DF152_PACKAGE_PIN'
    }
    [IO.File]::Copy($driver,(Join-Path $inputs 'witness.py'),$false)
    [IO.File]::Copy($installer,(Join-Path $inputs 'bundle_installer.py'),$false)
    [IO.File]::Copy($archive,(Join-Path $inputs 'candidate.zip'),$false)
    $checkoutAcl=Get-Acl -LiteralPath $repository
    $checkoutSddl=$checkoutAcl.GetSecurityDescriptorSddlForm($aclSections)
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

    $launchArgs=@('-I','-B','-S','..\inputs\witness.py','--archive','..\inputs\candidate.zip',
        '--pin',$PackagePin,'--sid',$account.SID.Value,'--checkout-probe',(Join-Path $repository 'tools\bundle_installer.py'))
    foreach ($arg in $launchArgs) { $start.ArgumentList.Add($arg) }
    if ((($launchArgs | ForEach-Object {$_.Length+3}) | Measure-Object -Sum).Sum + $python.FullName.Length -gt 950) {
        throw 'DF120_SHORT_COMMAND'
    }
    $proc=[Diagnostics.Process]::new()
    $proc.StartInfo=$start
    $procs.Add([pscustomobject]@{P=$proc; Started=$false})
    if (!$proc.Start()) { throw 'DF120_START' }
    $procs[$procs.Count-1].Started=$true
    $proc.StandardInput.Close()
    $pendingOut=$proc.StandardOutput.ReadToEndAsync()
    $pendingErr=$proc.StandardError.ReadToEndAsync()
    if (!$proc.WaitForExit(200000) -or !$pendingOut.Wait(10000) -or !$pendingErr.Wait(10000)) { throw 'DF120_EXEC_TIMEOUT' }
    $out=$pendingOut.GetAwaiter().GetResult()
    $err=$pendingErr.GetAwaiter().GetResult().TrimEnd()

    if ($proc.ExitCode -notin @(0,75) -or $err.Length -ne 0 -or $out.Trim() -cnotmatch '\ADF152_CASES \{[^\r\n]+\}\z') {
        # The child emits only fixed phase tags on intentional failures. Do not dump stderr.
        $last=($err -split '\r?\n' | Select-Object -Last 1)
        if ($last -cmatch '\ARuntimeError: ([A-Z_]{1,40})\z') { $reason=$Matches[1] }
        throw ('DF152_WITNESS_HOLD:' + $reason)
    }
    $report=$out.Trim()
    $cases=$report.Substring('DF152_CASES '.Length) | ConvertFrom-Json -AsHashtable
    if ($proc.ExitCode -eq 75) {
        if ($cases['overall'] -cne 'HOLD' -or $cases['native_junction'] -cne 'NOT_RUN' -or
            !$cases.ContainsKey('native_junction_error')) { throw 'DF152_HOLD_SCHEMA' }
        $structuredHold=$true
    } else {
        if ($cases['overall'] -cne 'PASS' -or $cases['native_junction'] -cne 'HOLD') { throw 'DF152_PASS_SCHEMA' }
        $passed=$true
    }
} finally {
    foreach ($handle in $procs) {
        try {
            if ($handle.Started -and !$handle.P.HasExited) {
                $handle.P.Kill($true)
                if (!$handle.P.WaitForExit(10000)) { throw 'DF120_STOP_CLEANUP' }
            }
        } catch { $cleanupOk=$false }
        try { $handle.P.Dispose() } catch { $cleanupOk=$false }
    }
    if ($null -ne $checkoutAcl) {
        try {
            Set-Acl -LiteralPath $repository -AclObject $checkoutAcl
            $liveAcl=Get-Acl -LiteralPath $repository
            if ($null -eq $checkoutSddl -or
                $liveAcl.GetSecurityDescriptorSddlForm($aclSections) -cne $checkoutSddl) {
                throw 'DF152_CHECKOUT_ACL_RESTORE'
            }
        } catch { $cleanupOk=$false }
    }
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
        try {
            Remove-LocalUser -SID $account.SID
            if (Get-LocalUser | Where-Object { $_.SID.Value -eq $account.SID.Value }) {
                throw 'DF152_ACCOUNT_CLEANUP'
            }
        } catch { $cleanupOk = $false }
    }
    if ($fixtureCreated) {
        try {
            $junction = Join-Path $root 'scratch\selected-workspace\distillflow-companion-candidate@0.1.0\payload'
            $node = Get-Item -LiteralPath $junction -Force -ErrorAction SilentlyContinue
            if ($null -ne $node -and ($node.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'DF152_UNREMOVED_REPARSE'
            }
            [IO.Directory]::Delete($root, $true)
            if (Test-Path -LiteralPath $root) { throw 'DF152_FIXTURE_CLEANUP' }
        } catch { $cleanupOk = $false }
    }
    [Array]::Clear($random,0,$random.Length)
    try { $secret.Dispose() } catch { $cleanupOk=$false }
    try { $runner.Dispose() } catch { $cleanupOk=$false }
    Write-Output ('DF152_CLEANUP_OK=' + $cleanupOk)
}
if ($null -ne $report) { Write-Output $report }
if (!$cleanupOk) { throw 'DF152_CLEANUP_HOLD' }
if ($structuredHold) { throw 'DF152_NATIVE_JUNCTION_NOT_RUN' }
if (!$passed) { throw 'DF152_WITNESS_HOLD' }
