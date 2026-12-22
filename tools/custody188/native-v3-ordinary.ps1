# Derived from the pinned ordinary-account witness 120, only the v3 path remains.
param([Parameter(Mandatory)][string]$PythonExe,[Parameter(Mandatory)][string]$Stage,[Parameter(Mandatory)][string]$NativeRoot,[ref]$PrivateEnvelope)
$privateMode=$PSBoundParameters.ContainsKey("PrivateEnvelope")
$ownedEnvelope=$null
if (!$privateMode) { throw "DF188_PRIVATE_SCOPE" }
if ($privateMode) { if ($null -eq $PrivateEnvelope -or $null -ne $PrivateEnvelope.Value) { throw "DF188_PRIVATE_SCOPE" } }
$ErrorActionPreference='Stop'
$targetRef=if ($privateMode) {'refs/heads/experiment/aws-custody-probe'} else {'refs/heads/work/w09-editor-packaged-custody-once'}
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne $targetRef -or $env:GITHUB_RUN_ATTEMPT -cne '1' -or
    $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$') { throw 'DF120_HOST_GUARD' }
$live = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '../..')).FullName
$native = Get-Item -LiteralPath $NativeRoot -Force
$repository = $native.FullName
if (!$native.PSIsContainer -or ($native.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
    $repository -ine $NativeRoot -or $native.Parent.FullName -ine $env:RUNNER_TEMP -or
    $native.Name -cnotmatch '\Adf188-native-[0-9a-f]{32}\z') { throw 'DF120_NATIVE_SCOPE' }
if ((& git -C $live rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF120_LIVE_SOURCE' }
if ((& git -C $live rev-list --parents -1 HEAD) -cne ($env:GITHUB_SHA+' 3392c34505a66db09b273af248dda18fcbe4f13c') -or $LASTEXITCODE -ne 0) { throw 'DF120_LIVE_PARENT' }
if (@(& git -C $live status --porcelain --untracked-files=all).Count -or $LASTEXITCODE -ne 0) { throw 'DF120_LIVE_DIRTY' }
if ((& git -C $repository rev-parse HEAD) -cne '6b934155a4a4506195e3de9da7c5feb2b9d22146' -or $LASTEXITCODE -ne 0) { throw 'DF120_NATIVE_SOURCE' }
if ((& git -C $repository rev-parse 'HEAD^{tree}') -cne '2495ba2f28f88b44c7f26c6cdfd9982ca2f78d9b' -or $LASTEXITCODE -ne 0) { throw 'DF120_NATIVE_TREE' }
if (@(& git -C $repository status --porcelain --untracked-files=all).Count -or $LASTEXITCODE -ne 0) { throw 'DF120_NATIVE_DIRTY' }
Assert-DfPrivate $live
Assert-DfPrivate $repository
$nativeTools=Join-Path $repository 'tools'
$pinPath=Join-Path $nativeTools 'v3-pins.json'
if ((Get-FileHash -LiteralPath $pinPath).Hash -ne '560fb6d1f53078b6a6504370889dbae0ac8dd567fd9b17ed1a1db26bca343200') { throw 'DF3_PINS' }
$cfg=Get-Content -LiteralPath $pinPath -Raw | ConvertFrom-Json -AsHashtable
$overridePin=Join-Path $PSScriptRoot 'native-witness-pins.json'
if ((Get-FileHash -LiteralPath $overridePin).Hash -ne '220a1cc7c5bb2aca592bfbd5afc86f6414f8f77b50b2ecfcf863caca38ccbc48') { throw 'DF188_OVERRIDE_PINS' }
$overrides=Get-Content -LiteralPath $overridePin -Raw | ConvertFrom-Json -AsHashtable
if ($overrides.Count -ne 3 -or @($overrides.Keys | Where-Object { $_ -cnotin @('installed_read_launcher.py','ordinary_editor.py','ordinary_installed_editor_harness.py') }).Count) { throw 'DF188_OVERRIDE_KEYS' }
foreach ($key in $overrides.Keys) { $cfg.witness[$key]=$overrides[$key] }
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
    $source=if ($overrides.ContainsKey($key)) { Join-Path (Join-Path $PSScriptRoot 'native-witness') $key } else { Join-Path $nativeTools $key }
    $files[$leaf]=@($source,$cfg.witness[$key])
}
$files['candidate.zip']=@((Join-Path $Stage 'product.zip'),$cfg.outputs['product.zip'])
$files['private_read_companion_141.py']=@((Join-Path $Stage 'stage/private_read_companion_141.py'),$cfg.outputs['stage/private_read_companion_141.py'])
$files['companion-assets.zip']=@((Join-Path $Stage 'df-v3-assets.zip'),$cfg.outputs['df-v3-assets.zip'])
if ($files.Count -ne 23) { throw 'DF3_COUNT' }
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
# BEGIN PURE DIAGNOSTICS
function Get-DfPrimaryLine([bool]$Passed,[bool]$Launched,[string]$Step,[string]$Reason) {
    $steps=@('ACCOUNT','PROFILE','FIXTURE','COPY','SDK_STAGE','EDITOR_ASSETS','ISOLATE','START','WAIT','RECEIPT')
    $reasons=@('OK','ERROR','ACCESS','IO','TIMEOUT','EXIT','STDERR','OUTPUT','PROCESS')
    if ($Step -cnotin $steps -or $Reason -cnotin $reasons -or
        ($Passed -and (!$Launched -or $Step -cne 'RECEIPT' -or $Reason -cne 'OK')) -or
        (!$Passed -and $Reason -ceq 'OK')) {
        return 'DF3_PRIMARY=UNKNOWN STEP=UNKNOWN REASON=UNKNOWN PRODUCT_WRITE=UNKNOWN CURRENT=UNKNOWN WRONG_BINDING_REFUSED=UNKNOWN'
    }
    if ($Passed) { return 'DF3_PRIMARY=PASS STEP=RECEIPT REASON=OK PRODUCT_WRITE=CONFIRMED CURRENT=PASS WRONG_BINDING_REFUSED=PASS' }
    $effect=if ($Launched) {'UNKNOWN'} else {'NOT_STARTED'}
    return ('DF3_PRIMARY=FAIL STEP='+$Step+' REASON='+$Reason+' PRODUCT_WRITE='+$effect+' CURRENT=UNKNOWN WRONG_BINDING_REFUSED=UNKNOWN')
}
function New-DfChecks {
    return [ordered]@{
        TREE='UNKNOWN'; PROCESS='UNKNOWN'; SOURCE_PRIVATE='UNKNOWN'; ACL_OWNER='UNKNOWN'
        ACL_GROUP='UNKNOWN'; ACL_DACL='UNKNOWN'; ACL_EXACT='UNKNOWN'; PROFILE_ACTION='UNKNOWN'
        ACCOUNT_ACTION='UNKNOWN'; ACCOUNT_SID='UNKNOWN'; PROFILE_RECORD='UNKNOWN'
        PROFILE_PATH='UNKNOWN'; FIXTURE='UNKNOWN'; DISPOSE='UNKNOWN'
    }
}
function Get-DfCleanupLine($Checks,[bool]$LegacyOk) {
    $required=New-DfChecks
    $ok=$LegacyOk -and $Checks.Count -eq $required.Count
    $failed=$false
    $parts=foreach ($key in $required.Keys) {
        $value=$Checks[$key]
        if ($value -isnot [string] -or $value -cnotin @('PASS','FAIL','UNKNOWN','ERROR','PRESENT','MISMATCH','TIMEOUT')) {
            $value='UNKNOWN'
        }
        if ($value -cne 'PASS') { $ok=$false }
        if ($value -cnotin @('PASS','UNKNOWN')) { $failed=$true }
        $key+'='+$value
    }
    $verdict=if ($ok) {'PASS'} elseif ($failed) {'FAIL'} else {'UNKNOWN'}
    return ('DF3_CLEANUP='+$verdict+' '+($parts -join ' '))
}
function Get-DfVerdict([string]$Primary,[string]$Cleanup) {
    $all=New-DfChecks
    foreach ($k in @($all.Keys)) { $all[$k]='PASS' }
    if ($Cleanup -cne (Get-DfCleanupLine $all $true)) {
        if ($Cleanup.StartsWith('DF3_CLEANUP=FAIL ')) { return 'DF3_CLEANUP' }
        return 'DF3_UNKNOWN'
    }
    if ($Primary -cne 'DF3_PRIMARY=PASS STEP=RECEIPT REASON=OK PRODUCT_WRITE=CONFIRMED CURRENT=PASS WRONG_BINDING_REFUSED=PASS') { return 'DF3_PRIMARY' }
    return 'DF3_ORDINARY_CLEAN'
}
# END PURE DIAGNOSTICS

$checks=New-DfChecks
$mayHaveStarted=$false
$primaryLine='DF3_PRIMARY=UNKNOWN STEP=UNKNOWN REASON=UNKNOWN PRODUCT_WRITE=UNKNOWN CURRENT=UNKNOWN WRONG_BINDING_REFUSED=UNKNOWN'
$detail='ERROR'
$procs = [Collections.Generic.List[object]]::new()

$fixtureCreated = $false
$expectedProfile = $null
$cleanupOk = $true
$phase = 'ACCOUNT'
$passed = $false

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
    $phase = 'PROFILE'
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
    $phase = 'FIXTURE'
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
    $phase='COPY'
    foreach ($key in $files.Keys) {
        $pair=$files[$key]
        $dest=Join-Path $inputs $key
        [IO.File]::Copy($pair[0],$dest,$false)
        Assert-ExactFile $dest $pair[1]
    }
    if (@(Get-ChildItem -LiteralPath $inputs -Force).Count -ne 23) { throw 'DF3_COUNT' }
    $phase='SDK_STAGE'
    Assert-DfPrivate $Stage
    $sdkSource=Join-Path $Stage 'sdk'
    $sdkTarget=Join-Path $inputs 'sdk'
    $sdkSourceInfo=Get-Item -LiteralPath $sdkSource -Force
    if (!$sdkSourceInfo.PSIsContainer -or ($sdkSourceInfo.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF3_SDK_SOURCE' }
    $sdkNodes=@(Get-ChildItem -LiteralPath $sdkSource -Force -Recurse)
    if ($sdkNodes.Count -lt 50 -or $sdkNodes.Count -gt 10000) { throw 'DF3_SDK_COUNT' }
    $null=New-Item -Path $sdkTarget -ItemType Directory
    Set-PrivateDirectory $sdkTarget 'ReadAndExecute' $inherit
    $copied=0
    foreach ($node in ($sdkNodes | Sort-Object { $_.FullName.Length })) {
        if ($node.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'DF3_SDK_LINK' }
        $rel=[IO.Path]::GetRelativePath($sdkSourceInfo.FullName,$node.FullName)
        if ([IO.Path]::IsPathRooted($rel) -or $rel.StartsWith('..') -or $rel.Contains(':')) { throw 'DF3_SDK_SCOPE' }
        $destination=Join-Path $sdkTarget $rel
        if ($node.PSIsContainer) {
            $null=New-Item -Path $destination -ItemType Directory
        } else {
            $expected=@{bytes=$node.Length;sha256=(Get-FileHash -LiteralPath $node.FullName).Hash}
            [IO.File]::Copy($node.FullName,$destination,$false)
            Assert-ExactFile $destination $expected
        }
        $copied+=1
    }
    $sdkPlaced=@(Get-ChildItem -LiteralPath $sdkTarget -Force -Recurse)
    if ($sdkPlaced.Count -ne $copied -or $copied -ne $sdkNodes.Count) { throw 'DF3_SDK_COUNT' }
    $readMask=[int]([Security.AccessControl.FileSystemRights]'ReadAndExecute, Synchronize')
    $sdkAllowed=@($admin.Value,$system.Value,$runner.User.Value,$account.SID.Value)
    foreach ($node in (@(Get-Item -LiteralPath $sdkTarget)+$sdkPlaced)) {
        if ($node.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'DF3_SDK_LINK' }
        $acl=Get-Acl -LiteralPath $node.FullName -ErrorAction Stop
        if ($acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -cnotin @($runner.User.Value,$admin.Value)) { throw 'DF3_SDK_OWNER' }
        $readOk=$false
        foreach ($ace in $acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])) {
            $id=$ace.IdentityReference.Value
            if ($id -cnotin $sdkAllowed -or $ace.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow) { throw 'DF3_SDK_ACL' }
            if ($id -ceq $account.SID.Value) {
                if (([int]$ace.FileSystemRights -band (-bnot $readMask)) -ne 0) { throw 'DF3_SDK_ACL' }
                if (([int]$ace.FileSystemRights -band [int][Security.AccessControl.FileSystemRights]::ReadAndExecute) -eq [int][Security.AccessControl.FileSystemRights]::ReadAndExecute) { $readOk=$true }
            }
        }
        if (!$readOk) { throw 'DF3_SDK_ACL' }
    }
    if (!(Test-Path -LiteralPath (Join-Path $sdkTarget 'mcp\__init__.py') -PathType Leaf)) { throw 'DF3_SDK_LAYOUT' }
    $phase='EDITOR_ASSETS'
    $editorZip=Join-Path $Stage 'editor.zip'
    $editorRoot=Join-Path $root 'editor-assets'
    $null=New-Item -Path $editorRoot -ItemType Directory
    Set-PrivateDirectory $editorRoot 'ReadAndExecute' $inherit
    Assert-ExactFile $editorZip @{ bytes=364487471; sha256='4e6ab3d7468ea9c0aeb743c81a38af44031605be9e410f62d6f830ed5e46d75a' }
    Expand-Archive -LiteralPath $editorZip -DestinationPath $editorRoot
    Assert-ExactFile (Join-Path $editorRoot 'Code.exe') @{ bytes=238351680; sha256='687df4b5cb1ba3858099dbeabe15e1b2b564ceae2b9533c59fcc709aa5b6806f' }
    $ext=Join-Path $editorRoot 'vscode_editor_witness'
    $null=New-Item -Path $ext -ItemType Directory
    foreach ($row in @(@('editor-package.json','package.json'),@('editor-extension.cjs','extension.cjs'),@('editor-test.cjs','test.cjs'))) {
        [IO.File]::Copy((Join-Path $inputs $row[0]),(Join-Path $ext $row[1]),$false)
        Assert-ExactFile (Join-Path $ext $row[1]) $cfg.witness[$row[0]]
    }
    $harness=Join-Path $inputs 'ordinary-harness'
    $fixtureStage=Join-Path $scratch ('df-w09-editor-'+$nonce)
    $null=New-Item -Path @($harness,$fixtureStage) -ItemType Directory
    Set-PrivateDirectory $harness 'ReadAndExecute' $inherit
    Set-PrivateDirectory $fixtureStage 'Modify' $inherit
    foreach ($name in @('ordinary_installed_editor_harness.py','ordinary_editor.py','private_job.py',
        'check_installed_local_confirmed_intent_preview_120.py','check_installed_local_result_registration_140.py','freeze_local_registration_host_140.py')) {
        $target=Join-Path $harness $name
        [IO.File]::Copy((Join-Path $inputs $name),$target,$false)
        Assert-ExactFile $target $cfg.witness[$name]
    }
    foreach ($row in @(@('candidate.zip','product.zip'),@('companion-assets.zip','assets.zip'),
        @('bundle_installer.py','bundle_installer.py'),@('private_read_companion_141.py','private_read_companion_141.py'),
        @('installed_read_launcher.py','installed_read_launcher.py'))) {
        [IO.File]::Copy((Join-Path $inputs $row[0]),(Join-Path $fixtureStage $row[1]),$false)
    }
    $phase='ISOLATE'
    $checkoutAcl=Get-Acl -LiteralPath $repository -ErrorAction Stop
    $checkoutBefore=$checkoutAcl.GetSecurityDescriptorSddlForm($sections)
    if ([string]::IsNullOrWhiteSpace($checkoutBefore)) { throw 'DF3_ACL_SNAPSHOT' }
    Assert-DfPrivate $repository
    Assert-DfPrivate $Stage
    $probe=Join-Path $repository 'preview\launch.py'
    if ((Get-FileHash -LiteralPath $probe).Hash -ine '6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e') { throw 'DF3_PROBE' }
    $checks.SOURCE_PRIVATE='PASS'

    $phase='START'
    $start=[Diagnostics.ProcessStartInfo]::new()
    $start.FileName=$python.FullName
    $start.UseShellExecute=$false
    $start.WorkingDirectory=$harness
    $start.RedirectStandardInput=$true
    $start.RedirectStandardOutput=$true
    $start.RedirectStandardError=$true
    $start.LoadUserProfile=$true
    $start.UserName=$userName
    $start.Domain=$env:COMPUTERNAME
    $start.Password=$secret
    $start.Environment.Clear()
    foreach ($name in @('SystemRoot','WINDIR','SystemDrive','GITHUB_ACTIONS','RUNNER_ENVIRONMENT','GITHUB_REPOSITORY','GITHUB_EVENT_NAME','GITHUB_REF','GITHUB_SHA','GITHUB_RUN_ATTEMPT')) {
        $start.Environment[$name]=[Environment]::GetEnvironmentVariable($name)
    }
    $start.Environment['PATH']=Join-Path $env:SystemRoot 'System32'
    foreach ($name in @('TEMP','TMP','APPDATA','LOCALAPPDATA','USERPROFILE')) { $start.Environment[$name]=$local }
    # Both supervisor (cwd scratch) and child (cwd inputs) resolve these sibling paths identically.
    $launchArgs=@('-I','-B','-S',(Join-Path $harness 'ordinary_installed_editor_harness.py'),
        '--stage',$fixtureStage,'--editor-assets',$editorRoot,'--checkout-probe',$probe,
        '--expected-sid',$accountSid,'--editor-exe-sha256','687df4b5cb1ba3858099dbeabe15e1b2b564ceae2b9533c59fcc709aa5b6806f')
    if ($privateMode) { $launchArgs+=@("--private-envelope") }
    foreach ($arg in $launchArgs) { $start.ArgumentList.Add($arg) }
    if ((($launchArgs | ForEach-Object {$_.Length+3}) | Measure-Object -Sum).Sum + $python.FullName.Length -gt 1200) {
        throw 'DF120_SHORT_COMMAND'
    }
    $proc=[Diagnostics.Process]::new()
    $proc.StartInfo=$start
    $mayHaveStarted=$true
    if (!$proc.Start()) { $proc.Dispose(); throw 'DF120_START' }
    $procs.Add([pscustomobject]@{P=$proc})
    $phase='WAIT'
    $proc.StandardInput.Close()
    $pendingOut=$proc.StandardOutput.ReadToEndAsync()
    $pendingErr=$proc.StandardError.ReadToEndAsync()
    if (!$proc.WaitForExit(640000) -or !$pendingOut.Wait(10000) -or !$pendingErr.Wait(10000)) { $detail='TIMEOUT'; throw 'DF120_EXEC_TIMEOUT' }
    $phase='RECEIPT'
    $out=$pendingOut.GetAwaiter().GetResult()
    $err=$pendingErr.GetAwaiter().GetResult()
    if ($privateMode -and $proc.ExitCode -eq 0 -and $err.Length -eq 0) {
        if ($out.Length -gt 45056) { throw 'DF188_PRIVATE_FRAME' }
        $match=[Text.RegularExpressions.Regex]::Match($out,'(?m)^DF188_PRIVATE_ENVELOPE=([A-Za-z0-9+/]{1,43692}={0,2})\r?\n\z')
        if (!$match.Success) { throw 'DF188_PRIVATE_FRAME' }
        $wire=$match.Groups[1].Value
        $ownedEnvelope=[Convert]::FromBase64String($wire)
        if ($ownedEnvelope.Length -lt 1 -or $ownedEnvelope.Length -gt 32768 -or
            [Convert]::ToBase64String($ownedEnvelope) -cne $wire) { throw 'DF188_PRIVATE_FRAME' }
        $out=$out.Substring(0,$out.LastIndexOf('DF188_PRIVATE_ENVELOPE=',[StringComparison]::Ordinal))
    }
    if ($proc.ExitCode -ne 0 -or $err.Length -ne 0 -or $out -cnotmatch '\ADF_W09_ORDINARY_DESKTOP_READY\r?\nDF_W09_FIXED_ORDINARY_INSTALL_OK\r?\nDF_W09_ORDINARY_SNAPSHOTS_UNCHANGED\r?\nDF_W09_EDITOR_PRIVATE_COUNTED_PAIR_OK\r?\nDF_W09_PACKAGED_CUSTODY_MODULES_OK\r?\nDF_W09_SAME_OCCURRENCE_LOCAL_VERSION_REOPEN_OK\r?\nDF_W09_EDITOR_MCP_CHILD_HANDLE_EXIT_ZERO\r?\nDF_W09_EDITOR_JOB_NATURAL_EXIT=PASS ACTIVE=0 PENDING_OUTER_ACL_CLEANUP\r?\n\z') {
        if ($out -cmatch '\ADF_W09_EDITOR_WORKER_CHECKPOINTS=([0-3])\r?\n\z') {
            [Console]::Out.WriteLine('DF_W09_EDITOR_WORKER_CHECKPOINTS='+$Matches[1])
        }
        if ($proc.ExitCode -eq 74 -and $err.Length -eq 0 -and
            $out -cmatch '\ADF_W09_POST_EXIT_HOLD=(INSTALL_BINDING|WITNESS_LOAD|CAPTURE_RECEIPTS|SEAL|RETAIN|REOPEN)\r?\n\z') {
            [Console]::Out.WriteLine('DF_W09_POST_EXIT_HOLD='+$Matches[1])
        }
        $detail=if ($proc.ExitCode -ne 0) {'EXIT'} elseif ($err.Length -ne 0) {'STDERR'} else {'OUTPUT'}
        throw 'DF120_ORDINARY_EXIT'
    }
    $passed=$true
    $detail='OK'
    # Only this exact success receipt implies the pinned Job accounting check passed.
    $checks.TREE='PASS'
} catch {
    if ($detail -ceq 'ERROR') {
        $detail=switch ($_.Exception.GetType().Name) {
            'UnauthorizedAccessException' {'ACCESS'}
            'IOException' {'IO'}
            'Win32Exception' {'PROCESS'}
            default {'ERROR'}
        }
    }
} finally {
    # The workflow captures the success pipeline. Emit only fixed diagnostic lines
    # on the parent console so an eventual throw cannot discard the earlier outcome.
    try {
        $primaryLine=Get-DfPrimaryLine $passed $mayHaveStarted $phase $detail
        [Console]::Out.WriteLine($primaryLine)
        [Console]::Out.Flush()
    } catch { $cleanupOk=$false }
    foreach ($handle in $procs) {
        try {
            if (!$handle.P.HasExited) {
                $handle.P.Kill($true)
                if (!$handle.P.WaitForExit(10000)) { $checks.PROCESS='TIMEOUT'; throw 'DF120_STOP_CLEANUP' }
            }
            $checks.PROCESS='PASS'
        } catch {
            if ($checks.PROCESS -cne 'TIMEOUT') { $checks.PROCESS='ERROR' }
            $cleanupOk=$false
        }
        try { $handle.P.Dispose() } catch { $checks.PROCESS='ERROR'; $cleanupOk=$false }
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
            $checks.PROFILE_ACTION='PASS'
        } catch { $checks.PROFILE_ACTION='ERROR'; $cleanupOk=$false }
    }
    if ($null -ne $account) {
        try {
            Remove-LocalUser -SID $account.SID
            $checks.ACCOUNT_ACTION='PASS'
        } catch { $checks.ACCOUNT_ACTION='ERROR'; $cleanupOk=$false }
    }
    if ($fixtureCreated) {
        try {
            $top=Get-Item -LiteralPath $root -Force
            if (!$top.PSIsContainer -or ($top.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                $top.FullName -ine (Join-Path ($env:SystemDrive + '\') ('dfci-' + $nonce))) { throw 'DF3_SCOPE' }
            [IO.Directory]::Delete($top.FullName,$true)
            if (Test-Path -LiteralPath $root) { $checks.FIXTURE='PRESENT'; throw 'DF3_REMAINS' }
            $checks.FIXTURE='PASS'
        } catch {
            if ($checks.FIXTURE -cne 'PRESENT') { $checks.FIXTURE='ERROR' }
            $cleanupOk=$false
        }
    }
    # Read the actual state again after disposal. Never log identities.
    if ($null -ne $checkoutAcl) {
        try {
            $observedAcl=Get-Acl -LiteralPath $repository -ErrorAction Stop
            $after=$observedAcl.GetSecurityDescriptorSddlForm($sections)
            $beforeParts=[Security.AccessControl.RawSecurityDescriptor]::new($checkoutBefore)
            $afterParts=[Security.AccessControl.RawSecurityDescriptor]::new($after)
            foreach ($pair in @(@('ACL_OWNER','Owner'),@('ACL_GROUP','Group'),@('ACL_DACL','Access'))) {
                $section=[Security.AccessControl.AccessControlSections]($pair[1])
                $checks[$pair[0]]=if ([string]::Equals($beforeParts.GetSddlForm($section),
                    $afterParts.GetSddlForm($section),[StringComparison]::Ordinal)) {'PASS'} else {'MISMATCH'}
            }
            if ([string]::IsNullOrWhiteSpace($checkoutBefore) -or
                ![string]::Equals($checkoutBefore,$after,[StringComparison]::Ordinal)) {
                $checks.ACL_EXACT='MISMATCH'; throw 'DF3_ACL_READBACK'
            }
            $checks.ACL_EXACT='PASS'
        } catch {
            if ($checks.ACL_EXACT -cne 'MISMATCH') { $checks.ACL_EXACT='ERROR' }
            $cleanupOk=$false
        }
    } elseif ($passed) { $cleanupOk=$false }
    if ($null -ne $account) {
        try {
            if ($accountSid -cnotmatch '^S-1-5-21(?:-\d+){4}$' -or
                $accountSid -cne $account.SID.Value) { throw 'DF3_SID_GUARD' }
            try {
                $usersNow=@(Get-LocalUser -ErrorAction Stop)
                if (!$usersNow.Count) { throw 'DF3_EMPTY_QUERY' }
                $checks.ACCOUNT_SID=if (@($usersNow | Where-Object {
                    $_.SID.Value -ceq $accountSid -or $_.Name -ieq $userName
                }).Count -ne 0) {'PRESENT'} else {'PASS'}
            } catch { $checks.ACCOUNT_SID='ERROR' }
            try {
                $remaining=@(Get-CimInstance -ClassName Win32_UserProfile -Filter "SID = '$accountSid'" -OperationTimeoutSec 4 -ErrorAction Stop)
                $checks.PROFILE_RECORD=if ($remaining.Count -ne 0) {'PRESENT'} else {'PASS'}
            } catch { $checks.PROFILE_RECORD='ERROR' }
            if ($expectedProfile) {
                try {
                    $checks.PROFILE_PATH=if (Test-Path -LiteralPath $expectedProfile -ErrorAction Stop) {'PRESENT'} else {'PASS'}
                } catch { $checks.PROFILE_PATH='ERROR' }
            }
            if ($checks.ACCOUNT_SID -cne 'PASS' -or $checks.PROFILE_RECORD -cne 'PASS' -or
                $checks.PROFILE_PATH -cne 'PASS') { throw 'DF3_READBACK' }
        } catch { $cleanupOk=$false }
    } elseif ($passed) { $cleanupOk=$false }
    $checks.DISPOSE='PASS'
    try { [Array]::Clear($random,0,$random.Length) } catch { $checks.DISPOSE='ERROR'; $cleanupOk=$false }
    try { $secret.Dispose() } catch { $checks.DISPOSE='ERROR'; $cleanupOk=$false }
    try { $runner.Dispose() } catch { $checks.DISPOSE='ERROR'; $cleanupOk=$false }
}
$cleanupLine=Get-DfCleanupLine $checks $cleanupOk
[Console]::Out.WriteLine($cleanupLine)
$verdict=Get-DfVerdict $primaryLine $cleanupLine
if ($verdict -cne 'DF3_ORDINARY_CLEAN') {
    if ($null -ne $ownedEnvelope) { [Array]::Clear($ownedEnvelope,0,$ownedEnvelope.Length) }
    throw $verdict
}
if ($privateMode) {
    if ($null -eq $ownedEnvelope) { throw 'DF188_PRIVATE_FRAME' }
    $PrivateEnvelope.Value=$ownedEnvelope
}
Write-Output 'DF3_ORDINARY_CLEAN'
