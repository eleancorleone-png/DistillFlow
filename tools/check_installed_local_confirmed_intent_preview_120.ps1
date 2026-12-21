param([Parameter(Mandatory)][string]$PythonExe,[string]$BundlePath,[string]$KitPath,[string]$OuterSha256,[string]$SdkHome,[string]$HostSchema,[switch]$HostConfigWitness,[Parameter(Mandatory)][string]$ExpectedBundleSha256,[Parameter(Mandatory)][string]$ExpectedInstallerSha256,[Parameter(Mandatory)][string]$PackageLabel,[switch]$Registration140,[string]$RegistrationProduct,[string]$RegistrationLauncher,[string]$RegistrationAdapter,[switch]$Companion141,[string]$CompanionAssets,[string]$ExpectedCompanionAssetsSha256,[string]$ExpectedCompanionEntrySha256,[switch]$CustodyReopen,[string]$CustodyCandidate)
$ErrorActionPreference = 'Stop'
if ($CustodyReopen -and ($Registration140 -or $Companion141 -or $KitPath -or $SdkHome -or $HostSchema -or
    $HostConfigWitness -or $CustodyCandidate -cnotmatch '^[0-9a-f]{40}$' -or
    $PackageLabel -cne 'distillflow-personal-cloud@0.92.0')) { throw 'DF120_CUSTODY_INPUT' }
$kitMode = [bool]$KitPath
$mcpMode = [bool]$SdkHome
$hostMode = [bool]$HostSchema
if ($Companion141 -and ($kitMode -or $mcpMode -or $hostMode -or $Registration140 -or $HostConfigWitness -or
    !$CompanionAssets -or $ExpectedCompanionAssetsSha256 -cnotmatch '^[0-9a-f]{64}$' -or
    $ExpectedCompanionEntrySha256 -cnotmatch '^[0-9a-f]{64}$' -or
    $PackageLabel -cne 'distillflow-personal-cloud@0.92.0')) { throw 'DF120_COMPANION_INPUT' }
if ($Registration140 -and (!$hostMode -or !$mcpMode -or $kitMode -or $HostConfigWitness -or
    $RegistrationProduct -cnotmatch '^[0-9a-f]{40}$' -or
    $RegistrationLauncher -cnotmatch '^[0-9a-f]{64}$' -or
    $RegistrationAdapter -cnotmatch '^[0-9a-f]{64}$' -or
    $PackageLabel -cne 'distillflow-personal-cloud@0.92.0')) { throw 'DF120_REGISTRATION_INPUT' }
if ($HostConfigWitness -and !$hostMode) { throw 'DF129_SCHEMA_REQUIRED' }
if ($hostMode -and !$mcpMode) { throw 'DF128_SDK_REQUIRED' }
if ($mcpMode -and !$kitMode -and !$Registration140) { throw 'DF126_KIT_REQUIRED' }
$targetRef = if ($CustodyReopen) { 'refs/heads/work/w09-w11-windows-ordinary-installed-reader-receipt-148' } elseif ($Companion141) { 'refs/heads/work/w09-packaged-private-read-companion-141' } elseif ($Registration140) { 'refs/heads/work/w09-local-retained-result-registration-140' } elseif ($HostConfigWitness) { 'refs/heads/work/w09-host-selection-config-witness-129' } elseif ($hostMode) { 'refs/heads/work/w09-local-host-launch-contract-128' } elseif ($mcpMode) { 'refs/heads/work/w09-local-mcp-preview-witness-126' } elseif ($kitMode) { 'refs/heads/work/w14-fixed-offline-delivery-kit-121' } else { 'refs/heads/work/w09-installed-local-confirmed-intent-preview-120' }
if (($kitMode -and ($BundlePath -or $OuterSha256 -cnotmatch '^[0-9a-f]{64}$')) -or
    (!$kitMode -and (!$BundlePath -or $OuterSha256))) { throw 'DF121_INPUT_MODE' }
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne $targetRef -or
    $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$') { throw 'DF120_HOST_GUARD' }
$repository = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
if ((& git -C $repository rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF120_SOURCE' }
$driver120 = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'check_installed_local_confirmed_intent_preview_120.py')
$driver = if ($CustodyReopen) {
    Get-Item -LiteralPath (Join-Path $PSScriptRoot 'check_installed_custody_reopen.py')
} elseif ($Companion141) {
    Get-Item -LiteralPath (Join-Path $PSScriptRoot 'check_installed_private_read_companion_141.py')
} elseif ($Registration140) {
    Get-Item -LiteralPath (Join-Path $PSScriptRoot 'check_installed_local_result_registration_140.py')
} else { $driver120 }
if ($PythonExe -notmatch '^[A-Za-z]:\\' -or [IO.Path]::GetFileName($PythonExe) -ine 'python.exe') { throw 'DF120_PYTHON' }
$python = Get-Item -LiteralPath $PythonExe
foreach ($item in @($driver,$driver120,$python)) {
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF120_INPUT' }
}
$bundle = if ($kitMode) { Get-Item -LiteralPath $KitPath } else { Get-Item -LiteralPath $BundlePath }
$filePin = if ($kitMode) { $OuterSha256 } else { $ExpectedBundleSha256 }
$maxBytes = if ($kitMode) { 35651584 } else { 33554432 }
$product = if ($CustodyReopen) { $CustodyCandidate } elseif ($kitMode) { 'f093d91864749e90d5b3dc18db8f66a81e12070f' } else { $env:GITHUB_SHA }
if ($ExpectedBundleSha256 -cnotmatch '^[0-9a-f]{64}$' -or $ExpectedInstallerSha256 -cnotmatch '^[0-9a-f]{64}$') {
    throw 'DF121_PIN_FORMAT'
}
if ($bundle.PSIsContainer -or ($bundle.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
    $bundle.Length -le 0 -or $bundle.Length -gt $maxBytes) { throw 'DF121_STAGED_ARCHIVE_TYPE' }
if ((Get-FileHash -LiteralPath $bundle.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $filePin) {
    throw 'DF121_STAGED_ARCHIVE_PIN'
}
if (!$kitMode) {
    $installer = Get-Item -LiteralPath (Join-Path $repository 'tools\bundle_installer.py')
    if ($installer.PSIsContainer -or ($installer.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-FileHash -LiteralPath $installer.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedInstallerSha256) {
        throw 'DF120_PACKAGE_PIN'
    }
}
if ($Companion141) {
    $companionEntry = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'private_read_companion_141.py')
    $companionArchive = Get-Item -LiteralPath $CompanionAssets
    foreach ($pinned in @(@($companionEntry,$ExpectedCompanionEntrySha256),@($companionArchive,$ExpectedCompanionAssetsSha256))) {
        $item = $pinned[0]
        if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -le 0 -or $item.Length -gt 100663296 -or
            (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $pinned[1]) { throw 'DF120_COMPANION_PIN' }
    }
}
$checkoutAcl=$null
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
    $candidateDriver=Join-Path $inputs 'witness.py'
    [IO.File]::Copy($driver.FullName,$candidateDriver,$false)
    if ($kitMode) {
        [IO.File]::Copy($bundle.FullName,(Join-Path $inputs 'kit.zip'),$false)
    } else {
        [IO.File]::Copy($bundle.FullName,(Join-Path $inputs 'candidate.zip'),$false)
        [IO.File]::Copy($installer.FullName,(Join-Path $inputs 'bundle_installer.py'),$false)
    }
    if ($mcpMode) {
        $sdk = Get-Item -LiteralPath $SdkHome
        if (!$sdk.PSIsContainer -or ($sdk.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF126_SDK_PATH' }
        Copy-Item -LiteralPath $sdk.FullName -Destination (Join-Path $inputs 'sdk') -Recurse
        [IO.File]::Copy((Join-Path $PSScriptRoot 'local_preview_mcp_protocol.py'),(Join-Path $inputs 'local_preview_mcp_protocol.py'),$false)
        if ($hostMode) {
            foreach ($name in @('local_mcpb_host_preview_128.py','mcpb_manifest_128.json')) {
                [IO.File]::Copy((Join-Path $PSScriptRoot $name),(Join-Path $inputs $name),$false)
            }
            [IO.File]::Copy($HostSchema,(Join-Path $inputs 'mcpb-manifest-v0.4.schema.json'),$false)
        } else {
            [IO.File]::Copy((Join-Path $PSScriptRoot 'local_mcp_preview_126.py'),(Join-Path $inputs 'local_mcp_preview_126.py'),$false)
        }
    }
    if ($CustodyReopen) {
        foreach ($name in @('check_installed_local_confirmed_intent_preview_120.py','check_installed_local_result_registration_140.py','freeze_local_registration_host_140.py')) {
            $item = Get-Item -LiteralPath (Join-Path $PSScriptRoot $name)
            if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF120_INPUT' }
            [IO.File]::Copy($item.FullName,(Join-Path $inputs $name),$false)
        }
    }
    if ($Registration140) {
        foreach ($name in @('check_installed_local_confirmed_intent_preview_120.py','freeze_local_registration_host_140.py')) {
            $record = Get-Item -LiteralPath (Join-Path $PSScriptRoot $name)
            if ($record.PSIsContainer -or ($record.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF120_INPUT' }
            [IO.File]::Copy($record.FullName,(Join-Path $inputs $name),$false)
        }
    }
    if ($Companion141) {
        foreach ($name in @('check_installed_local_confirmed_intent_preview_120.py','check_installed_local_result_registration_140.py','freeze_local_registration_host_140.py')) {
            $record = Get-Item -LiteralPath (Join-Path $PSScriptRoot $name)
            if ($record.PSIsContainer -or ($record.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF120_INPUT' }
            [IO.File]::Copy($record.FullName,(Join-Path $inputs $name),$false)
        }
        [IO.File]::Copy($companionEntry.FullName,(Join-Path $inputs 'private_read_companion_141.py'),$false)
        [IO.File]::Copy($companionArchive.FullName,(Join-Path $inputs 'companion-assets.zip'),$false)
    }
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
    $modeArgs = if ($kitMode) {
        @('--kit',(Join-Path $inputs 'kit.zip'),'--outer-sha256',$OuterSha256)
    } else {
        @('--installer',(Join-Path $inputs 'bundle_installer.py'),'--bundle',(Join-Path $inputs 'candidate.zip'))
    }
    $launchArgs=@('-I','-B','-S',$candidateDriver) + $modeArgs + @(
                  '--sha256',$ExpectedBundleSha256,
                  '--installer-sha256',$ExpectedInstallerSha256,
                  '--package-label',$PackageLabel,
                  '--candidate-commit',$product,
                  '--scratch',$scratch,
                  '--checkout-probe',(Join-Path $repository 'preview\launch.py'))
    if ($mcpMode) { $launchArgs += @('--sdk-home',(Join-Path $inputs 'sdk')) }
    if ($Registration140) {
        $launchArgs=@('-I','-B','-S','..\inputs\witness.py',
            '--installed',(Join-Path 'install' $PackageLabel),
            '--installer','..\inputs\bundle_installer.py',
            '--archive','..\inputs\candidate.zip',
            '--tooling','..\inputs','--sdk','..\inputs\sdk','--scratch','.',
            '--checkout-probe',(Join-Path $repository 'preview\launch.py'),
            '--candidate',$RegistrationProduct,'--archive-sha256',$ExpectedBundleSha256,
            '--launcher-sha256',$RegistrationLauncher,'--adapter-sha256',$RegistrationAdapter)
    }
    if ($Companion141) {
        $launchArgs=@('-I','-B','-S','..\inputs\witness.py',
            '--installer','..\inputs\bundle_installer.py',
            '--product-archive','..\inputs\candidate.zip',
            '--assets','..\inputs\companion-assets.zip',
            '--entry','..\inputs\private_read_companion_141.py','--scratch','.',
            '--checkout-probe',(Join-Path $repository 'preview\launch.py'),
            '--entry-sha256',$ExpectedCompanionEntrySha256,'--assets-sha256',$ExpectedCompanionAssetsSha256)
    }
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
    if (!$proc.WaitForExit(200000) -or !$pendingOut.Wait(10000) -or !$pendingErr.Wait(10000)) { throw 'DF120_EXEC_TIMEOUT' }
    $out=$pendingOut.GetAwaiter().GetResult()
    $err=$pendingErr.GetAwaiter().GetResult().TrimEnd()
    # 140's sterile allowlist is intentionally separate from all raw stdout/stderr.
    if ($CustodyReopen -and $err -cmatch '\ADF140_HOLD:(NONE|ORIGINAL|REVISION):[A-Z_]{1,40}:[A-Z_0-9]{1,50}\z') { $script:reason=$err }
    if ($Registration140 -and $err -cmatch '\ADF140_HOLD:(NONE|ORIGINAL|REVISION):(BOOT|INPUTS|HOST_ADMISSION|SOURCE_FREE|INSTALL_INIT|INSTALL|INSTALLED_PIN|EXTERNAL_VERIFY|FIXTURE|SEED_GUIDED|SEED_BINDING|SEED_REVIEW|SEED_REVISION|SEED_RETAIN|WRITER_DENIAL|WRITER_PROMPT|WRITER_CONFIRM|WRITER_DUPLICATE|ADAPTER_STAGE|ADAPTER_CONFIG|SDK_CALL|ADAPTER_DENIAL|FINAL_CHECK):(ACCESS|MISSING|TIMEOUT|FORMAT|INTERRUPTED|REJECTED|DF128_SERVER_(ENV|DESCRIPTOR|SDK|STDIO)|DF128_CLIENT_(SDK|SESSION|INIT|LIST)|DF128_CALL_(OTHER_BINDING|STALE_BINDING|OTHER_SELECTOR|CURRENT))\z') {
        $script:reason=$err
    }
    if ($Companion141 -and $err -cmatch '\ADF141_WITNESS_HOLD:(INPUTS|INSTALL|SEED|CONSENT_DENIED|ASSEMBLE|SDK_SETUP|SDK_EXACT|NO_MUTATION):(REJECTED|TIMEOUT|ACCESS|MISSING|INTERRUPTED)\z') {
        $script:reason=$err
    }
    if (!$Registration140 -and !$Companion141 -and $err -cmatch '\ADF120_HOLD:[A-Z0-9_]{1,60}:[A-Za-z0-9_]{1,60}:[A-Z0-9_]{1,65}:[0-9]{1,10}\z') {
        $script:reason=$err
    }
    if ($proc.ExitCode -ne 0 -or $err -or !$out -or $out.Length -gt 4096) { throw 'DF120_ORDINARY_EXIT' }
    $row=ConvertFrom-Json -InputObject $out -AsHashtable
    if ($CustodyReopen) {
        if ($row.Count -ne 7 -or $row.status -cne 'PASS_WINDOWS_ORDINARY_INSTALLED_FRESH_READER_SYNTHETIC' -or
            $row.ordinary -ne $true -or $row.installed_guard -ne $true -or $row.fresh_installed_reader -ne $true -or $row.actual_editor_capture -ne $false -or
            $row.live_s3 -ne $false -or $row.formal_acceptance -ne $false) { throw 'DF120_CUSTODY_RESULT' }
    } elseif ($Companion141) {
        if ($row.Count -ne 5 -or $row.status -cne 'PASS_BOUNDED_141_INSTALLED_PRIVATE_COMPANION' -or
            $row.original -ne $true -or $row.revision -ne $true -or $row.sdk_runtime_without_checkout -ne $true -or
            $row.model_or_formal_acceptance -ne $false) { throw 'DF120_COMPANION_RESULT' }
    } elseif ($Registration140) {
        if ($row.Count -ne 5 -or $row.status -cne 'PASS_BOUNDED_140_WINDOWS_HOSTED_REGISTRATION' -or
            $row.original -ne $true -or $row.revision -ne $true -or $row.ordinary -ne $true -or
            $row.model_or_formal_acceptance -ne $false) { throw 'DF120_REGISTRATION_RESULT' }
    } else {
    if ($row.status -cne 'DF120_INSTALLED_LOCAL_VERIFY_RESULT_PASS' -or $row.source_free -ne $true -or
        $row.exact_opt_in_confirmed_intent -ne $true -or $row.opt_in_path_and_wrong_binding_refused -ne $true -or
        $row.exact_minimal_current_preview -ne $true -or $row.preview_stale_mixed_binding_refused -ne $true -or
        $row.ordinary -ne $true -or $row.external_verify_before_run -ne $true -or
        $row.observed_eligible_writes_only -ne $true -or $row.bundle_sha256 -cne $ExpectedBundleSha256 -or
        $row.installer_sha256 -cne $ExpectedInstallerSha256) { throw 'DF120_ORDINARY_RESULT' }
    if ($kitMode -and ($row.verified_kit_before_install -ne $true -or $row.kit_members -ne 4 -or
        $row.outer_sha256 -cne $OuterSha256)) { throw 'DF121_KIT_CONSUMER_RESULT' }
    if ($mcpMode -and $row.local_mcp_stdio_witness -ne $true) { throw 'DF126_WITNESS_PAYLOAD' }
    if ($hostMode -and $row.mcpb_host_launch_contract -ne $true) { throw 'DF128_HOST_CONTRACT' }
    if ($HostConfigWitness -and $row.mcpb_operator_config_witness -ne $true) { throw 'DF129_HOST_CONFIG' }
    }
    $report=ConvertTo-Json -InputObject $row -Compress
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
        try { [IO.Directory]::Delete($root, $true) } catch { $cleanupOk = $false }
    }
    [Array]::Clear($random,0,$random.Length)
    $secret.Dispose()
    $runner.Dispose()
}
if ($Companion141) { Write-Output ('DF141_CLEANUP_OK=' + $cleanupOk); Write-Output ('DF141_PRIMARY_OK=' + $passed) }
if ($Registration140) { Write-Output ('DF140_CLEANUP_OK=' + $cleanupOk); Write-Output ('DF140_PRIMARY_OK=' + $passed) }
if (!$cleanupOk) { throw 'DF120_CLEANUP_HOLD' }
if (!$passed) { throw ('DF120_HOLD:'+$phase+':'+$failureCode+':'+$reason) }
if ($Companion141) { Write-Output "DF141_NATIVE_WINDOWS $report" } elseif ($Registration140) { Write-Output "DF140_NATIVE_WINDOWS $report" } else { Write-Output "DF120_NATIVE_WINDOWS $report" }
