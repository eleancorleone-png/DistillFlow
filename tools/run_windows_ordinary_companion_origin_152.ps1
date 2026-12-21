[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$PythonExe,
    [Parameter(Mandatory)][string]$PackagePin,
    [Parameter(Mandatory)][string]$InstallerPin,
    [string]$FixedKit156,
    [string]$ResumeBundle158,
    [string]$PinnedInstaller160,
    [switch]$GuidedKeep161,
    [switch]$RetainedRevision164,
    [switch]$SameSession169,
    [switch]$TwoDecisions171,
    [switch]$CloudRead174,
    [switch]$CloudRead177,
    [switch]$NativePreview175,
    [string]$HostedAssets174
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$kitMode=[bool]$FixedKit156
$resumeMode=[bool]$ResumeBundle158
$native160=[bool]$PinnedInstaller160
if ($native160 -and !$resumeMode) { throw 'DF160_MODE' }
$cloudRead = ([bool]$CloudRead174 -or [bool]$CloudRead177)
if ($CloudRead174 -and $CloudRead177) { throw 'DF177_CONFLICT' }
if ($NativePreview175 -and (!$native160 -or $GuidedKeep161 -or $RetainedRevision164 -or $SameSession169 -or $TwoDecisions171 -or $cloudRead)) { throw 'DF175_MODE' }
if (($cloudRead -ne [bool]$HostedAssets174) -or
    ($cloudRead -and (!$native160 -or $GuidedKeep161 -or $RetainedRevision164 -or $SameSession169 -or $TwoDecisions171))) {
    throw 'DF174_MODE'
}
if ($TwoDecisions171 -and (!$native160 -or $GuidedKeep161 -or $RetainedRevision164 -or $SameSession169)) { throw 'DF171_MODE' }
if ($SameSession169 -and (!$native160 -or $GuidedKeep161 -or $RetainedRevision164)) { throw 'DF169_MODE' }
if ($RetainedRevision164 -and (!$native160 -or $GuidedKeep161)) { throw 'DF164_MODE' }
if ($GuidedKeep161 -and !$native160) { throw 'DF161_MODE' }
$resumeTag=if ($CloudRead177) { 'DF177' } elseif ($NativePreview175) { 'DF175' } elseif ($CloudRead174) { 'DF174' } elseif ($TwoDecisions171) { 'DF171' } elseif ($SameSession169) { 'DF169' } elseif ($RetainedRevision164) { 'DF164' } elseif ($GuidedKeep161) { 'DF161' } elseif ($native160) { 'DF160' } else { 'DF158' }
if ($kitMode -and $resumeMode) { throw 'DF158_CONFLICTING_MODES' }
$targetRef=if ($CloudRead177) { 'refs/heads/work/w09-one-shot-typed-vscode-dual-read-177' } elseif ($NativePreview175) { 'refs/heads/work/w09-ordinary-installed-dual-intent-read-175' } elseif ($CloudRead174) { 'refs/heads/work/w09-one-shot-synthetic-vscode-dual-read-174' } elseif ($TwoDecisions171) { 'refs/heads/work/w14-ordinary-windows-two-decision-revision-result-171' } elseif ($SameSession169) { 'refs/heads/work/w14-ordinary-windows-same-session-review-revision-169' } elseif ($RetainedRevision164) { 'refs/heads/work/w14-ordinary-windows-revision-after-retained-original-164' } elseif ($GuidedKeep161) { 'refs/heads/work/w14-ordinary-windows-guided-keep-161' } elseif ($native160) { 'refs/heads/work/w14-fixed-installer-native-resume-proof-160' } elseif ($resumeMode) { 'refs/heads/work/w14-ordinary-windows-installed-resume-status-158' } elseif ($kitMode) { 'refs/heads/work/w14-ordinary-windows-fixed-offline-kit-156' } else {
    'refs/heads/work/w09-windows-ordinary-companion-origin-152'
}
if ($env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_ACTIONS -cne 'true' -or
    $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or $env:GITHUB_RUN_ATTEMPT -cne '1' -or
    $env:GITHUB_REF -cne $targetRef) { throw 'DF152_HOST' }
$python=Get-Item -LiteralPath $PythonExe
$repository=(Get-Item -LiteralPath (Split-Path -Parent $PSScriptRoot)).FullName
$installer=Join-Path $PSScriptRoot 'bundle_installer.py'
$driver=Join-Path $PSScriptRoot 'check_windows_ordinary_companion_origin_152.py'
if ($native160) {
    $driver=Join-Path $PSScriptRoot 'check_windows_installed_resume_status_158.py'
    $installer=$PinnedInstaller160
    $prefix=if ($CloudRead177) { 'df177' } elseif ($NativePreview175) { 'df175' } elseif ($CloudRead174) { 'df174' } elseif ($TwoDecisions171) { 'df171' } elseif ($SameSession169) { 'df169' } elseif ($RetainedRevision164) { 'df164' } elseif ($GuidedKeep161) { 'df161' } else { 'df160' }
    $archiveLength=if ($NativePreview175) { 1311238 } elseif ($cloudRead) { 1311238 } elseif ($TwoDecisions171) { 1309437 } elseif ($SameSession169) { 1305092 } elseif ($RetainedRevision164) { 1289122 } elseif ($GuidedKeep161) { 1280201 } else { 1278533 }
    $approvedPackage=if ($NativePreview175) { 'ffaaedb29ae25804c72498dbaf6b4e9e5d3cbe0175470387334f05a38c170f80' } elseif ($cloudRead) { 'ffaaedb29ae25804c72498dbaf6b4e9e5d3cbe0175470387334f05a38c170f80' } elseif ($TwoDecisions171) { '6588820228c81be005ae366d8896bad7c73d809403c841dd5eec857294cf859e' } elseif ($SameSession169) { '3c9d844384f5daec8e805a720deeacb71651c8768aa5c66302cae2c43fe959bc' } elseif ($RetainedRevision164) { '0c2d4ce4f8da7a8d00ea8745ad314268412d6574b06d6df589b362c666a2588e' } elseif ($GuidedKeep161) { '2f3caa3baccdfa53dc0bf386f3e41b0b63f75265b97e45053dae34daa4ab3309' } else {
        '8beabc04d9e9137cfaef4a5e9e4de2dd503b5faf003b94b2a787b6287af9d505'
    }
    $expectedName="$prefix-source-$env:GITHUB_RUN_ID-$env:GITHUB_RUN_ATTEMPT"
    $checks=[ordered]@{
        CHECKOUT_PARENT={ (Get-Item -LiteralPath $repository).Parent.FullName -ieq
                          (Get-Item -LiteralPath $env:GITHUB_WORKSPACE).FullName }
        CHECKOUT_NAME={ (Get-Item -LiteralPath $repository).Name -ceq $expectedName }
        CHECKOUT_OBJECT={
            $s=Get-Item -LiteralPath $repository
            $s.PSIsContainer -and -not ($s.Attributes -band [IO.FileAttributes]::ReparsePoint)
        }
        CHECKOUT_PROTECTED={(Get-Acl -LiteralPath $repository).AreAccessRulesProtected}
        ARCHIVE_OBJECT={
            $a=Get-Item -LiteralPath $ResumeBundle158
            !$a.PSIsContainer -and -not ($a.Attributes -band [IO.FileAttributes]::ReparsePoint)
        }
        ARCHIVE_LENGTH={(Get-Item -LiteralPath $ResumeBundle158).Length -eq $archiveLength}
        PACKAGE_PIN={$PackagePin -ceq $approvedPackage}
        INSTALLER_PIN={$InstallerPin -ceq '792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32'}
        ARCHIVE_BYTES={(Get-FileHash -LiteralPath $ResumeBundle158 -Algorithm SHA256).Hash.ToLowerInvariant() -ceq $PackagePin}
        INSTALLER_OBJECT={
            $i=Get-Item -LiteralPath $installer
            !$i.PSIsContainer -and -not ($i.Attributes -band [IO.FileAttributes]::ReparsePoint)
        }
        INSTALLER_BLOB_BYTES={(Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant() -ceq $InstallerPin}
    }
    $admission=[ordered]@{}
    foreach ($stage in $checks.Keys) {
        # Never hash an ineligible object or use a caller-declared mismatched pin.
        if (($stage -ceq 'CHECKOUT_PROTECTED' -and ($admission['CHECKOUT_OBJECT'] -cne 'PASS' -or
                                                      $admission['CHECKOUT_PARENT'] -cne 'PASS' -or
                                                      $admission['CHECKOUT_NAME'] -cne 'PASS')) -or
            ($stage -ceq 'ARCHIVE_LENGTH' -and $admission['ARCHIVE_OBJECT'] -cne 'PASS') -or
            ($stage -ceq 'ARCHIVE_BYTES' -and ($admission['ARCHIVE_OBJECT'] -cne 'PASS' -or $admission['ARCHIVE_LENGTH'] -cne 'PASS' -or $admission['PACKAGE_PIN'] -cne 'PASS')) -or
            ($stage -ceq 'INSTALLER_BLOB_BYTES' -and ($admission['INSTALLER_OBJECT'] -cne 'PASS' -or $admission['INSTALLER_PIN'] -cne 'PASS'))) {
            $admission[$stage]='NOT_RUN'
            continue
        }
        try {
            $observed=@(& $checks[$stage])
            $admission[$stage]=if ($observed.Count -eq 1 -and $observed[0] -is [bool] -and $observed[0]) { 'PASS' } else { 'HOLD' }
        } catch { $admission[$stage]='UNKNOWN' }
    }
    Write-Output ($resumeTag + '_ADMISSION ' + ($admission | ConvertTo-Json -Compress))
    if (@($admission.Values | Where-Object { $_ -cne 'PASS' }).Count) { throw ($resumeTag + '_PRE_ADMISSION_HOLD') }
    $resumeArchive=Get-Item -LiteralPath $ResumeBundle158
} elseif ($resumeMode) {
    $driver=Join-Path $PSScriptRoot 'check_windows_installed_resume_status_158.py'
    $resumeArchive=Get-Item -LiteralPath $ResumeBundle158
    $source=Get-Item -LiteralPath $repository
    if ($source.Parent.FullName -ine $env:GITHUB_WORKSPACE -or
        $source.Name -cne "df158-source-$env:GITHUB_RUN_ID-$env:GITHUB_RUN_ATTEMPT" -or
        ($source.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        !$source.PSIsContainer -or !(Get-Acl -LiteralPath $repository).AreAccessRulesProtected -or
        $resumeArchive.PSIsContainer -or ($resumeArchive.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        $PackagePin -cne '8beabc04d9e9137cfaef4a5e9e4de2dd503b5faf003b94b2a787b6287af9d505' -or
        $InstallerPin -cne '792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32' -or
        (Get-FileHash -LiteralPath $resumeArchive.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $PackagePin -or
        (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant() -cne $InstallerPin) {
        throw 'DF158_PROTECTED_CHECKOUT_OR_ARCHIVE'
    }
} elseif ($kitMode) {
    $driver=Join-Path $PSScriptRoot 'check_windows_fixed_offline_kit_156.py'
    $kit=Get-Item -LiteralPath $FixedKit156
    if ($kit.PSIsContainer -or ($kit.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        $kit.Length -ne 1290367 -or
        (Get-FileHash -LiteralPath $kit.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne
            '04543f78ac650a00dc8056acf060e04cee19711e6d60bbc3e7e9ee41a2eb07d2' -or
        $PackagePin -cne 'c899fde598dcc5609d60ea62f9f678e90ed095da08be097f3aa9f86ab3761982' -or
        $InstallerPin -cne '792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32') {
        throw 'DF156_FIXED_PINS'
    }
} elseif ((Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant() -cne $InstallerPin) {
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
. (Join-Path $PSScriptRoot 'windows_cleanup_receipt_153.ps1')
$cleanup=New-DF153CleanupReceipt
$accountAttempted=$false
$profilePathPlanned=$false
$fixtureAttempted=$false
$aclAttempted=$false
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
    $accountAttempted=$true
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
    $profilePathPlanned=$true
    $phase = 'fixture'
    $fixtureAttempted=$true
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

    if ($resumeMode) {
        [IO.File]::Copy($driver,(Join-Path $inputs 'witness.py'),$false)
        [IO.File]::Copy($resumeArchive.FullName,(Join-Path $inputs 'candidate.zip'),$false)
        [IO.File]::Copy($installer,(Join-Path $inputs 'bundle_installer.py'),$false)
        if ($GuidedKeep161 -or $RetainedRevision164 -or $SameSession169 -or $TwoDecisions171 -or $cloudRead -or $NativePreview175) {
            $name='check_windows_installed_guided_keep_161.py'
            [IO.File]::Copy((Join-Path $PSScriptRoot $name),(Join-Path $inputs $name),$false)
        }
        if ($RetainedRevision164 -or $TwoDecisions171 -or $cloudRead -or $NativePreview175) {
            $name='check_windows_installed_retained_revision_164.py'
            [IO.File]::Copy((Join-Path $PSScriptRoot $name),(Join-Path $inputs $name),$false)
        }
        if ($SameSession169) {
            $name='check_windows_installed_same_session_review_revision_169.py'
            [IO.File]::Copy((Join-Path $PSScriptRoot $name),(Join-Path $inputs $name),$false)
        }
        if ($TwoDecisions171 -or $cloudRead -or $NativePreview175) {
            $name='check_windows_installed_two_decision_revision_result_171.py'
            [IO.File]::Copy((Join-Path $PSScriptRoot $name),(Join-Path $inputs $name),$false)
        }
        if ($NativePreview175) {
            $name='check_native_dual_intent_175.py'
            [IO.File]::Copy((Join-Path $PSScriptRoot $name),(Join-Path $inputs $name),$false)
        }
        if ($cloudRead) {
            $assetRoot=Get-Item -LiteralPath $HostedAssets174 -Force
            $tempRoot=Get-Item -LiteralPath $env:RUNNER_TEMP -Force
            $assetPattern = if ($CloudRead177) { '\Adf177-host-[a-f0-9]{32}\z' } else { '\Adf174-host-[a-f0-9]{32}\z' }
            if (!$assetRoot.PSIsContainer -or ($assetRoot.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                $assetRoot.Parent.FullName -ine $tempRoot.FullName -or $assetRoot.Name -cnotmatch $assetPattern) {
                throw 'DF174_ASSET_LOCATION'
            }
            $wanted=@('editor','editor-extension','sdk','production_owned_stdio.py','production_read_session.py',
                      'windows_inherited_byte_pipe.py','windows_pipe_writer.py')
            $observed=@(Get-ChildItem -LiteralPath $assetRoot.FullName -Force)
            if ($observed.Count -ne $wanted.Count -or @($observed | Where-Object { $_.Name -cnotin $wanted }).Count) {
                throw 'DF174_ASSET_SET'
            }
            $dirs=[System.Collections.Generic.Stack[string]]::new()
            $dirs.Push($assetRoot.FullName)
            $assetCount=0
            while ($dirs.Count -gt 0) {
                $dir=$dirs.Pop()
                foreach ($node in @(Get-ChildItem -LiteralPath $dir -Force)) {
                    $assetCount += 1
                    if ($assetCount -gt 28000 -or ($node.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                        throw 'DF174_ASSET_TYPE'
                    }
                    if ($node.PSIsContainer) { $dirs.Push($node.FullName) }
                }
            }
            foreach ($name in $wanted) {
                Copy-Item -LiteralPath (Join-Path $assetRoot.FullName $name) -Destination $inputs -Recurse -ErrorAction Stop
            }
            $bridgeFiles=if ($CloudRead177) {
                @('host177_bridge.py','check_installed_synthetic_vscode_dual_177.py')
            } else { @('host174_bridge.py','check_installed_synthetic_vscode_dual_174.py') }
            foreach ($name in $bridgeFiles) {
                [IO.File]::Copy((Join-Path $PSScriptRoot $name),(Join-Path $inputs $name),$false)
            }
        }
        foreach ($name in @('private_job.py','check_installed_local_confirmed_intent_preview_120.py',
                            'check_installed_local_result_registration_140.py','freeze_local_registration_host_140.py')) {
            [IO.File]::Copy((Join-Path $PSScriptRoot $name),(Join-Path $inputs $name),$false)
        }
    } elseif ($kitMode) {
        [IO.File]::Copy($driver,(Join-Path $inputs 'witness.py'),$false)
        [IO.File]::Copy((Join-Path $PSScriptRoot 'private_job.py'),(Join-Path $inputs 'private_job.py'),$false)
        [IO.File]::Copy($kit.FullName,(Join-Path $inputs 'kit.zip'),$false)
    } else {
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
    }
    $checkoutAcl=Get-Acl -LiteralPath $repository
    $checkoutSddl=$checkoutAcl.GetSecurityDescriptorSddlForm($aclSections)
    if (!$resumeMode) {
        $aclAttempted=$true
        Set-PrivateDirectory $repository '' $inherit
    }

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
    if ($cloudRead) { $start.Environment['GITHUB_RUN_ATTEMPT']=$env:GITHUB_RUN_ATTEMPT }
    $start.Environment['PATH']=Join-Path $env:SystemRoot 'System32'
    foreach ($name in @('TEMP','TMP','APPDATA','LOCALAPPDATA','USERPROFILE')) { $start.Environment[$name]=$local }

    if ($resumeMode) {
        $launchArgs=@('-I','-B','-S','..\inputs\witness.py','--scratch',$scratch,'--pin',$PackagePin,
            '--sid',$account.SID.Value,'--checkout-probe',(Join-Path $repository 'distillflow\local_verify_result.py'))
    } elseif ($kitMode) {
        $launchArgs=@('-I','-B','-S','..\inputs\witness.py','--scratch',$scratch,
            '--sid',$account.SID.Value,'--checkout-probe',(Join-Path $repository 'tools\bundle_installer.py'))
    } else {
        $launchArgs=@('-I','-B','-S','..\inputs\witness.py','--archive','..\inputs\candidate.zip',
            '--pin',$PackagePin,'--sid',$account.SID.Value,'--checkout-probe',(Join-Path $repository 'tools\bundle_installer.py'))
    }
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

    if ($resumeMode) {
        if ($proc.ExitCode -ne 0 -or $err.Length -ne 0 -or $out.Trim().Length -gt 4096 -or
            $out.Trim() -cnotmatch ("\A" + $resumeTag + '_CASES \{[^\r\n]+\}\z')) {
            if ($err -cmatch ("\A" + $resumeTag + '_HOLD:[A-Z0-9_]{1,60}\z')) { throw $err }
            throw ($resumeTag + '_HOLD:UNKNOWN')
        }
        $resultPrefix=$resumeTag + '_CASES '
        $cases=$out.Trim().Substring($resultPrefix.Length) | ConvertFrom-Json -AsHashtable
        if ($NativePreview175) {
            if ($cases['status'] -cne 'PASS_ORDINARY_INSTALLED_DUAL_INTENT_READ' -or
                $cases['product_commit'] -cne '1fad667d04c37c18898d849a3f14e9a310440db6' -or $cases['package_sha256'] -cne $PackagePin -or
                $cases['ordinary_sid'] -ne $true -or $cases['externally_verified'] -ne $true -or
                $cases['protected_checkout_denied'] -ne $true -or $cases['fresh_actual_cli'] -ne $true -or
                $cases['original_keep_confirmations'] -ne 1 -or
                $cases['local_read_only'] -ne $true -or $cases['wrong_exit'] -ne 2 -or
                $cases['wrong_empty_stdout'] -ne $true -or $cases['revised_confirmed_only'] -ne $true -or
                $cases['objects_unchanged'] -ne $true -or $cases['editor_invoked'] -ne $false -or
                $cases['model_invoked'] -ne $false -or $cases['worker_exit'] -ne 0 -or
                $cases['natural_active_zero'] -ne $true) { throw 'DF175_RESULT' }
        } elseif ($cloudRead) {
            if ($cases['status'] -cne 'PASS_ORDINARY_VSCODE_DUAL_SYNTHETIC_READ' -or
                $cases['product_commit'] -cne '1fad667d04c37c18898d849a3f14e9a310440db6' -or
                $cases['package_sha256'] -cne $PackagePin -or $cases['worker_exit'] -ne 0 -or
                $cases['native_host_version'] -cne '1.151.1' -or $cases['ordinary_sid'] -ne $true -or
                $cases['externally_verified'] -ne $true -or $cases['protected_checkout_denied'] -ne $true -or
                $cases['scope'] -cne 'ONE_SHOT_SYNTHETIC_LOCAL_HOST' -or $cases['host_fixture_grant'] -ne $true -or
                $cases['previous_registered_route_used'] -ne $false -or $cases['model_invoked'] -ne $false -or
                $cases['body_attempts'] -ne 1 -or $cases['body_bytes'] -lt 1 -or $cases['body_bytes'] -gt 16384 -or
                $cases['body_sha256'] -cnotmatch '\A[0-9a-f]{64}\z' -or
                $cases['request_bound'] -ne $true -or $cases['wrong_pin_empty'] -ne $true -or
                $cases['read_completed'] -ne $true -or $cases['readonly_project_unchanged'] -ne $true -or
                $cases['native_eof'] -ne $true -or $cases['direct_owner_exit'] -ne $true -or
                $cases['natural_active_zero'] -ne $true) { throw ($resumeTag+'_RESULT') }
        } elseif ($TwoDecisions171) {
            $ok=$cases['accepted']; $no=$cases['declined']
            if ($cases['status'] -cne 'PASS_ORDINARY_INSTALLED_TWO_DECISION_REVISION_RESULT' -or
                $cases['product_commit'] -cne '1c590c8f3575bff0c8ededb3bd8f9b937b46fd4f' -or
                $cases['ordinary_sid'] -ne $true -or $cases['protected_checkout_denied'] -ne $true -or
                $cases['externally_verified'] -ne $true -or $cases['natural_active_zero'] -ne $true -or
                $cases['worker_exit'] -ne 0 -or $cases['package_sha256'] -cne $PackagePin -or
                $cases['original_keep_confirmations'] -ne 2 -or
                $ok['first_confirmations'] -ne 1 -or $no['first_confirmations'] -ne 1 -or
                $ok['second_confirmations'] -ne 1 -or $no['second_confirmations'] -ne 0 -or
                $ok['exit'] -ne 0 -or $no['exit'] -ne 2 -or
                $ok['new_revision_count'] -ne 1 -or $no['new_revision_count'] -ne 1 -or
                $ok['new_revised_result_count'] -ne 1 -or $no['new_revised_result_count'] -ne 0 -or
                $ok['originals_unchanged'] -ne $true -or $no['originals_unchanged'] -ne $true -or
                $ok['distinct_prompts_no_early_write'] -ne $true -or
                $no['distinct_prompts_no_early_write'] -ne $true -or
                $ok['metadata']['revised_result_binding'] -cne 'MATCH' -or
                $no['metadata']['revision_result_status'] -cne 'NOT_RETAINED' -or
                $ok['metadata']['task_completion'] -cne 'UNKNOWN' -or
                $no['metadata']['task_completion'] -cne 'UNKNOWN') { throw 'DF171_RESULT' }
        } elseif ($SameSession169) {
            if ($cases['status'] -cne 'PASS_ORDINARY_INSTALLED_SAME_SESSION_REVIEW_REVISION' -or
                $cases['product_commit'] -cne '04008fceceb33de64f394b2a133148b0378d8b20' -or
                $cases['protected_checkout_denied'] -ne $true -or $cases['ordinary_sid'] -ne $true -or
                $cases['externally_verified'] -ne $true -or $cases['natural_active_zero'] -ne $true -or
                $cases['worker_exit'] -ne 0 -or $cases['package_sha256'] -cne $PackagePin -or
                $cases['original_keep_confirmations'] -ne 1 -or $cases['wrong_original_binding_exit'] -ne 2 -or
                $cases['wrong_original_binding_no_prompt_no_write'] -ne $true -or
                $cases['revision_confirmations'] -ne 1 -or $cases['new_revision_count'] -ne 1 -or
                $cases['same_session_display_exact'] -ne $true -or $cases['external_review_digest_input'] -ne $false -or
                $cases['original_objects_unchanged'] -ne $true -or
                $cases['reviewed_display_sha256'] -cnotmatch '\A[0-9a-f]{64}\z' -or
                $cases['metadata']['task_completion'] -cne 'UNKNOWN' -or
                $cases['original_result_unchanged'] -ne $true -or $cases['original_draft_unchanged'] -ne $true -or
                $cases['revised_source_absent'] -ne $true -or
                $cases['metadata']['status'] -cne 'LOCAL_REVISED_DRAFT_STATUS_ONLY' -or
                $cases['metadata']['retained_result_scope'] -cne 'ORIGINAL' -or
                $cases['metadata']['revision_result_status'] -cne 'NOT_RETAINED') { throw 'DF169_RESULT' }
        } elseif ($RetainedRevision164) {
            if ($cases['status'] -cne 'PASS_ORDINARY_INSTALLED_RETAINED_REVISION_WITNESS' -or
                $cases['product_commit'] -cne 'fac16f03d3553d30b58fc203c8d190234794c581' -or
                $cases['protected_checkout_denied'] -ne $true -or $cases['ordinary_sid'] -ne $true -or
                $cases['externally_verified'] -ne $true -or $cases['natural_active_zero'] -ne $true -or
                $cases['worker_exit'] -ne 0 -or $cases['package_sha256'] -cne $PackagePin -or
                $cases['original_keep_confirmations'] -ne 1 -or $cases['wrong_original_binding_exit'] -ne 2 -or
                $cases['wrong_original_binding_no_prompt_no_write'] -ne $true -or
                $cases['revision_confirmations'] -ne 1 -or $cases['new_revision_count'] -ne 1 -or
                $cases['original_result_unchanged'] -ne $true -or $cases['original_draft_unchanged'] -ne $true -or
                $cases['revised_source_absent'] -ne $true -or
                $cases['metadata']['status'] -cne 'LOCAL_REVISED_DRAFT_STATUS_ONLY' -or
                $cases['metadata']['retained_result_scope'] -cne 'ORIGINAL' -or
                $cases['metadata']['revision_result_status'] -cne 'NOT_RETAINED') { throw 'DF164_RESULT' }
        } elseif ($GuidedKeep161) {
            if ($cases['status'] -cne 'PASS_ORDINARY_INSTALLED_GUIDED_KEEP_WITNESS' -or
                $cases['protected_checkout_denied'] -ne $true -or $cases['ordinary_sid'] -ne $true -or
                $cases['externally_verified'] -ne $true -or $cases['natural_active_zero'] -ne $true -or
                $cases['worker_exit'] -ne 0 -or $cases['package_sha256'] -cne $PackagePin -or
                $cases['exact_verdict_first'] -ne $true -or $cases['fresh_prompt'] -ne $true -or
                $cases['no_write_before_confirmation'] -ne $true -or $cases['synthetic_confirmations'] -ne 1 -or
                $cases['retained_leaf_count'] -ne 1 -or $cases['prior_binding_preview'] -ne $false -or
                $cases['occupied_exit'] -ne 2 -or $cases['occupied_no_overwrite'] -ne $true -or
                $cases['fresh_original_readback'] -ne $true -or $cases['fresh_resume_status'] -ne $true -or
                $cases['old_material_paths_absent'] -ne $true) { throw 'DF161_RESULT' }
        } elseif ($cases['status'] -cne 'PASS_ORDINARY_INSTALLED_RESUME_STATUS_WITNESS' -or
            $cases['protected_checkout_denied'] -ne $true -or $cases['ordinary_sid'] -ne $true -or
            $cases['natural_active_zero'] -ne $true -or $cases['worker_exit'] -ne 0 -or
            $cases['wrong_pin_exit'] -ne 2 -or $cases['two_reads_workspace_unchanged'] -ne $true -or
            $cases['package_sha256'] -cne $PackagePin) { throw 'DF158_RESULT' }
        $report=$out.Trim()
        $passed=$true
    } elseif ($kitMode) {
        if ($proc.ExitCode -ne 0 -or $err.Length -ne 0 -or $out.Trim().Length -gt 4096 -or
            $out.Trim() -cnotmatch '\ADF156_CASES \{[^\r\n]+\}\z') {
            $last=($err -split '\r?\n' | Select-Object -Last 1)
            $reason=if ($last -cmatch '\ADF156_HOLD:[A-Z0-9_]{1,60}\z') { $last } else { 'DF156_HOLD:UNKNOWN' }
            throw $reason
        }
        $cases=$out.Trim().Substring('DF156_CASES '.Length) | ConvertFrom-Json -AsHashtable
        if ($cases['status'] -cne 'PASS_FIXED_KIT_ORDINARY_WINDOWS_OBSERVED' -or $cases['ordinary_sid'] -ne $true -or
            $cases['natural_active_zero'] -ne $true -or $cases['worker_exit'] -ne 0 -or
            $cases['native_job_total'] -lt 5 -or $cases['wrong_pin_exit'] -ne 2 -or $cases['wrong_pin_no_write'] -ne $true) {
            throw 'DF156_RESULT'
        }
        $report=$out.Trim()
        $passed=$true
    } else {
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
    }
} finally {
    Invoke-DF153CleanupCheck $cleanup direct_process {
        if ($procs.Count -eq 0) { return 'NOT_CREATED' }
        $stopFailure=$false
        $stopTimeout=$false
        foreach ($handle in $procs) {
            try {
                if (!$handle.Started) { $stopFailure=$true; continue }
                if (!$handle.P.HasExited) {
                    $handle.P.Kill($true)
                    if (!$handle.P.WaitForExit(10000)) { $stopTimeout=$true; continue }
                }
                if (!$handle.P.HasExited) { $stopFailure=$true }
            } catch { $stopFailure=$true }
        }
        if ($stopTimeout) { throw [TimeoutException]::new() }
        if ($stopFailure) { return 'UNKNOWN' }
        return 'VERIFIED'
    }
    Invoke-DF153CleanupCheck $cleanup process_handle {
        if ($procs.Count -eq 0) { return 'NOT_CREATED' }
        $disposeFailure=$false
        foreach ($handle in $procs) {
            try { $handle.P.Dispose() } catch { $disposeFailure=$true }
        }
        if ($disposeFailure) { return 'UNKNOWN' }
        return 'DISPOSE_COMPLETED'
    }
    Invoke-DF153CleanupCheck $cleanup checkout_acl {
        if (!$aclAttempted) {
            if (!$resumeMode) { return 'NOT_CREATED' }
            if ($null -eq $checkoutSddl) { return 'UNKNOWN' }
            $current=Get-Acl -LiteralPath $repository
            if ($current.GetSecurityDescriptorSddlForm($aclSections) -cne $checkoutSddl) { return 'RESTORE_MISMATCH' }
            return 'VERIFIED'
        }
        if ($null -eq $checkoutAcl -or $null -eq $checkoutSddl) { return 'UNKNOWN' }
        Set-Acl -LiteralPath $repository -AclObject $checkoutAcl
        $liveAcl=Get-Acl -LiteralPath $repository
        if ($liveAcl.GetSecurityDescriptorSddlForm($aclSections) -cne $checkoutSddl) { return 'RESTORE_MISMATCH' }
        return 'VERIFIED'
    }
    Invoke-DF153CleanupCheck $cleanup profile {
        if (!$accountAttempted) { return 'NOT_CREATED' }
        if (!$profilePathPlanned -or $null -eq $expectedProfile -or $null -eq $account) { return 'UNKNOWN' }
        for ($i = 1; $i -le 5; $i++) {
            $matchesProfile = @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4)
            if ($matchesProfile.Count -ne 1 -or !$matchesProfile[0].Loaded) { break }
            Start-Sleep -Milliseconds 400
        }
        if ($matchesProfile.Count -eq 0) {
            if (Test-Path -LiteralPath $expectedProfile) { return 'UNSAFE_OBJECT' }
        } else {
            if ($matchesProfile.Count -ne 1 -or $matchesProfile[0].SID -cne $account.SID.Value -or
                $matchesProfile[0].Special -ne $false -or $matchesProfile[0].Loaded -ne $false -or
                $matchesProfile[0].LocalPath -ine $expectedProfile) { return 'UNSAFE_OBJECT' }
            $profile = Get-Item -LiteralPath $expectedProfile -Force
            if (!$profile.PSIsContainer -or ($profile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                return 'UNSAFE_OBJECT'
            }
            Remove-CimInstance -InputObject $matchesProfile[0] -OperationTimeoutSec 4
            if ((Test-Path -LiteralPath $expectedProfile) -or
                @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
                return 'STILL_PRESENT'
            }
        }
        return 'VERIFIED'
    }
    Invoke-DF153CleanupCheck $cleanup local_account {
        if (!$accountAttempted) { return 'NOT_CREATED' }
        if ($null -eq $account) { return 'UNKNOWN' }
        Remove-LocalUser -SID $account.SID
        if (Get-LocalUser | Where-Object { $_.SID.Value -eq $account.SID.Value }) {
            return 'STILL_PRESENT'
        }
        return 'VERIFIED'
    }
    Invoke-DF153CleanupCheck $cleanup fixture_root {
        if (!$fixtureAttempted) { return 'NOT_CREATED' }
        if (!$fixtureCreated) { return 'UNKNOWN' }
        if (!$TwoDecisions171 -and !$cloudRead -and !$NativePreview175) {
            $relativeGuard=if ($resumeMode) { 'scratch\selected-private-project' } elseif ($kitMode) { 'scratch\workspace' } else {
                'scratch\selected-workspace\distillflow-companion-candidate@0.1.0\payload'
            }
            $junction = Join-Path $root $relativeGuard
            $node = $null
            try { $node = Get-Item -LiteralPath $junction -Force -ErrorAction Stop }
            catch [System.Management.Automation.ItemNotFoundException] {}

            if ($null -ne $node -and ($node.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                return 'UNSAFE_OBJECT'
            }
        }
        if ($TwoDecisions171 -or $cloudRead -or $NativePreview175) {
            # Validate this run-owned tree without descending through indirect objects.
            $rootObject = Get-Item -LiteralPath $root -Force -ErrorAction Stop
            if (!$rootObject.PSIsContainer -or ($rootObject.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                return 'UNSAFE_OBJECT'
            }
            $dirs = [System.Collections.Generic.Stack[string]]::new()
            $dirs.Push($rootObject.FullName)
            $count = 0
            while ($dirs.Count -gt 0) {
                $path = $dirs.Pop()
                foreach ($entry in @(Get-ChildItem -LiteralPath $path -Force -ErrorAction Stop)) {
                    $count += 1
                    if ($count -gt 30000 -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                        return 'UNSAFE_OBJECT'
                    }
                    if ($entry.PSIsContainer) { $dirs.Push($entry.FullName) }
                }
            }
        }
        [IO.Directory]::Delete($root, $true)
        if (Test-Path -LiteralPath $root) { return 'STILL_PRESENT' }
        return 'VERIFIED'
    }
    Invoke-DF153CleanupCheck $cleanup password_buffer {
        [Array]::Clear($random,0,$random.Length)
        foreach ($byte in $random) { if ($byte -ne 0) { return 'UNKNOWN' } }
        return 'VERIFIED'
    }
    Invoke-DF153CleanupCheck $cleanup credential_handle {
        $secret.Dispose()
        return 'DISPOSE_COMPLETED'
    }
    Invoke-DF153CleanupCheck $cleanup runner_identity_handle {
        $runner.Dispose()
        return 'DISPOSE_COMPLETED'
    }
    $cleanupReceipt=Get-DF153CleanupReceipt $cleanup
    Write-Output ('DF153_CLEANUP ' + ($cleanupReceipt | ConvertTo-Json -Depth 5 -Compress))
    $cleanupLabel=if ($resumeMode) { $resumeTag + '_CLEANUP_OK=' } elseif ($kitMode) { 'DF156_CLEANUP_OK=' } else { 'DF152_CLEANUP_OK=' }
    Write-Output ($cleanupLabel + ($cleanupReceipt.overall -ceq 'VERIFIED'))
}
if ($null -ne $report) { Write-Output $report }
if ($cleanupReceipt.overall -cne 'VERIFIED') { throw 'DF152_CLEANUP_HOLD' }
if ($structuredHold) { throw 'DF152_NATIVE_JUNCTION_NOT_RUN' }
if (!$passed) { throw 'DF152_WITNESS_HOLD' }
