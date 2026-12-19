param([Parameter(Mandatory)][string]$PythonExe,[Parameter(Mandatory)][string]$BundlePath,[Parameter(Mandatory)][string]$ExpectedBundleSha256)
$ErrorActionPreference = 'Stop'
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne 'refs/heads/work/v1-installed-synthetic-project-verdict-reopen-100' -or
    $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$') { throw 'DF100_HOST_GUARD' }
$repository = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
if ((& git -C $repository rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF100_SOURCE' }
$driver = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'check_installed_project_verdict_reopen_100.py')
if ($PythonExe -notmatch '^[A-Za-z]:\\' -or [IO.Path]::GetFileName($PythonExe) -ine 'python.exe') { throw 'DF100_PYTHON' }
$python = Get-Item -LiteralPath $PythonExe
foreach ($item in @($driver,$python)) {
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF100_INPUT' }
}
$bundle = Get-Item -LiteralPath $BundlePath
$installer = Get-Item -LiteralPath (Join-Path $repository 'tools\bundle_installer.py')
if ($ExpectedBundleSha256 -cnotmatch '^[0-9a-f]{64}$' -or $bundle.PSIsContainer -or
    ($bundle.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $bundle.Length -gt 1572864 -or
    (Get-FileHash -LiteralPath $bundle.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedBundleSha256 -or
    ((& git -C $repository hash-object --no-filters $installer.FullName) -cne '024e02d6a50a38060976c290c11bd53efddc83fe')) {
    throw 'DF100_PACKAGE_PIN'
}
$checkoutAcl=$null
# Native disposable-account and isolated-profile primitives derived from the fixed 094 witness.
$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$users = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$runner = [Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]::new($runner)).IsInRole($admin)) {
    throw 'DF100_ORDINARY_ACCOUNT_PROVISION_HOLD'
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


function Start-Child([string]$Mode,[string[]]$ProductArgv=@()) {
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $python.FullName
    $start.UseShellExecute = $false
    $start.WorkingDirectory = $scratch
    $start.RedirectStandardInput = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.StandardInputEncoding = [Text.UTF8Encoding]::new($false)
    if ($Mode -cin @('candidate','product')) {
        $start.LoadUserProfile = $true
        $start.UserName = $userName
        $start.Domain = $env:COMPUTERNAME
        $start.Password = $secret
        $entry = $candidateDriver
    } else { $entry = $driver.FullName }
    $start.Environment.Clear()
    foreach ($name in @('SystemRoot','WINDIR','SystemDrive')) {
        $start.Environment[$name] = [Environment]::GetEnvironmentVariable($name)
    }
    $start.Environment['PATH'] = Join-Path $env:SystemRoot 'System32'
    foreach ($name in @('TEMP','TMP','APPDATA','LOCALAPPDATA','USERPROFILE')) { $start.Environment[$name] = $local }
    $boot = @{candidate_sid=$account.SID.Value;broker_sid=$runner.User.Value;protected=$protected; checkout_probe=(Join-Path $repository 'preview\launch.py'); inputs=$inputs; scratch=$scratch; source_commit=$env:GITHUB_SHA; bundle_sha256=$ExpectedBundleSha256; product_argv=$ProductArgv}
    if ($Mode -cnotin @('candidate','product')) { $boot.repository = $repository }
    $start.Environment['DF100_TEST_BOOT'] = ConvertTo-Json -InputObject $boot -Compress
    if (($start.FileName.Length + $entry.Length + 64) -gt 900) { throw 'DF100_SHORT_COMMAND' }
    foreach ($arg in @('-I','-B','-S',$entry,$Mode)) { $start.ArgumentList.Add($arg) }
    $proc = [Diagnostics.Process]::new()
    $proc.StartInfo = $start
    if (!$proc.Start()) { $proc.Dispose(); throw 'DF100_START' }
    $handle = [pscustomobject]@{P=$proc; Err=$proc.StandardError.ReadToEndAsync(); Ch=[Guid]::NewGuid().ToString('N')}
    $procs.Add($handle)
    return $handle
}
function Read-Row($Handle) {
    $pending = $Handle.P.StandardOutput.ReadLineAsync()
    if (!$pending.Wait(60000)) { throw 'DF100_TIMEOUT' }
    $row = $pending.GetAwaiter().GetResult()
    if (!$row -or $row.Length -gt 12288) {
        if ($Handle.Err.IsCompleted) {
            $safe = $Handle.Err.GetAwaiter().GetResult().Trim()
            if ($safe -cmatch '\ADF100_WITNESS_HOLD:[a-zA-Z0-9_]{1,90}\z') { $script:reason = $safe }
        }
        throw 'DF100_BOUNDED_ROW'
    }
    ConvertFrom-Json -InputObject $row -AsHashtable
}
function Write-Row($Handle,[hashtable]$Message) {
    $json = ConvertTo-Json -InputObject $Message -Depth 7 -Compress
    if ($json.Length -gt 12000) { throw 'DF100_BOUNDED_REQUEST' }
    $Handle.P.StandardInput.WriteLine($json)
    $Handle.P.StandardInput.Flush()
}
function Bytes($Handle,[bool]$ExpectedReadbackHold=$false) {
    $bytes=[IO.MemoryStream]::new()
    try {
        $pending=$Handle.P.StandardOutput.BaseStream.CopyToAsync($bytes)
        if (!$pending.Wait(35000) -or !$Handle.P.WaitForExit(35000) -or !$Handle.Err.Wait(10000)) { throw 'DF100_PRODUCT_TIMEOUT' }
        $errorText=$Handle.Err.GetAwaiter().GetResult()
        if ($ExpectedReadbackHold) {
            if ($Handle.P.ExitCode -ne 2 -or $bytes.Length -ne 0 -or
                $errorText.TrimEnd() -cne 'SYNTHETIC_PROJECT_VERDICT_READBACK_UNAVAILABLE') {
                $script:reason = 'DF100_EXPECTED_TAMPER_DENIAL_NOT_OBSERVED'
                throw 'DF100_TAMPER_PRODUCT_WIRE'
            }
        } elseif ($bytes.Length -lt 1 -or $bytes.Length -gt 8192 -or $errorText) {
            if ($errorText.TrimEnd() -ceq 'SYNTHETIC_PROJECT_VERDICT_READBACK_UNAVAILABLE') {
                $script:reason = 'DF100_UNEXPECTED_READBACK_HOLD'
            }
            throw 'DF100_PRODUCT_WIRE'
        }
        return @{stdout_b64=[Convert]::ToBase64String($bytes.ToArray());exit=$Handle.P.ExitCode}
    } finally { $bytes.Dispose() }
}
function Raw-Input($Handle,[string]$Encoded) {
    $data=[Convert]::FromBase64String($Encoded)
    if (!$data.Length -or $data.Length -gt 12288) { throw 'DF100_RELAY_LIMIT' }
    $Handle.P.StandardInput.BaseStream.Write($data,0,$data.Length)
    $Handle.P.StandardInput.BaseStream.Flush()
    $Handle.P.StandardInput.Close()
}
function Finish-Child($Handle, [bool]$Stop) {
    if ($Stop) { Write-Row $Handle @{kind='stop'} }
    $Handle.P.StandardInput.Close()
    if (!$Handle.P.WaitForExit(30000) -or !$Handle.Err.Wait(30000)) { throw 'DF100_EXIT_TIMEOUT' }
    if ($Handle.P.ExitCode -ne 0 -or $Handle.Err.GetAwaiter().GetResult()) { throw 'DF100_EXIT_STATUS' }
}
function Start-Candidate {
    $child = Start-Child 'candidate'
    $hello = Read-Row $child
    if ($hello.kind -cne 'hello' -or $hello.pid -ne $child.P.Id -or
        $hello.ordinary -ne $true -or $hello.elevated -ne $false -or $child.P.HasExited) {
        throw 'DF100_CANDIDATE_IDENTITY'
    }
    $child
}
function Broker([hashtable]$request) {
    Write-Row $trusted $request
    Read-Row $trusted
}
function Case($Peer,[string]$Name,[string]$Expected,[bool]$Revoke=$false) {
    $kind = if ($Revoke) { 'revoke' } else { 'offer' }
    $offer = Broker @{kind=$kind;pid=$Peer.P.Id;channel=$Peer.Ch;case=$Name}
    if ($offer.kind -cne 'offer' -or $Peer.P.HasExited) { throw 'DF100_OFFER' }
    Write-Row $Peer $offer
    $request = Read-Row $Peer
    if ($request.kind -cne 'request' -or $Peer.P.HasExited) { throw 'DF100_REQUEST' }
    $reply = Broker @{kind='dispatch';pid=$Peer.P.Id;channel=$Peer.Ch;request=$request.request}
    if ($reply.kind -cne 'step' -or $reply.case -cne $Name -or $reply.status -cne $Expected) { throw 'DF100_STEP' }
}
function Host-Step([string]$Name) {
    $check = Broker @{kind=$Name}
    if ($check.kind -cne 'step' -or $check.case -cne $Name -or $check.status -cne 'OK') { throw 'DF100_HOST_STEP' }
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
        throw 'DF100_TEMP_SID_PROVISION_HOLD'
    }
    $phase = 'profile'
    $usersRoot = Get-Item -LiteralPath (Join-Path ($env:SystemDrive + '\') 'Users')
    if (!$usersRoot.PSIsContainer -or ($usersRoot.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'DF100_PROFILE_ROOT'
    }
    $plannedProfile = Join-Path $usersRoot.FullName $userName
    $filter = "SID = '$($account.SID.Value)'"
    if ((Test-Path -LiteralPath $plannedProfile) -or
        @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
        throw 'DF100_PREEXISTING_PROFILE'
    }
    $expectedProfile = $plannedProfile
    $phase = 'fixture'
    $null=New-Item -Path $root -ItemType Directory
    $fixtureCreated=$true
    $inputs=Join-Path $root 'inputs'
    $scratch=Join-Path $root 'scratch'
    $local=Join-Path $root 'local'
    $protected=Join-Path $root 'protected'
    Set-PrivateDirectory $root 'ReadAndExecute' 'None'
    $null=New-Item -Path @($inputs,$scratch,$local,$protected) -ItemType Directory
    $inherit=[Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
    Set-PrivateDirectory $inputs 'ReadAndExecute' $inherit
    Set-PrivateDirectory $scratch 'Modify' $inherit
    Set-PrivateDirectory $local 'Modify' $inherit
    Set-PrivateDirectory $protected '' $inherit
    $candidateDriver=Join-Path $inputs 'witness.py'
    [IO.File]::Copy($driver.FullName,$candidateDriver,$false)
    [IO.File]::Copy($bundle.FullName,(Join-Path $inputs 'candidate.zip'),$false)
    [IO.File]::Copy($installer.FullName,(Join-Path $inputs 'bundle_installer.py'),$false)
    $checkoutAcl=Get-Acl -LiteralPath $repository
    Set-PrivateDirectory $repository '' $inherit
    $phase='installed-ordinary-setup'
    $ordinary=Start-Candidate
    Write-Row $ordinary @{kind='install'}
    $install=Read-Row $ordinary
    if ($install.kind -cne 'installed' -or $install.source_free -ne $true) { throw 'DF100_INSTALL' }
    $workspace=Join-Path $scratch 'workspace'
    $installed=Join-Path $workspace 'distillflow-personal-cloud@0.80.0'
    Set-PrivateDirectory $workspace 'ReadAndExecute' $inherit
    Set-PrivateDirectory $installed 'ReadAndExecute' $inherit
    $phase='old-broker-create'
    $trusted=Start-Child 'broker-a'
    $aPid=$trusted.P.Id
    $hello=Read-Row $trusted
    if ($hello.kind -cne 'broker-ready' -or $hello.pid -ne $aPid -or $trusted.P.HasExited) { throw 'DF100_A_READY' }
    Case $ordinary 'create' 'OPEN'
    $phase='trusted-observed-installed-evaluation'
    $early=Broker @{kind='rejected-observation';pid=$ordinary.P.Id;channel=$ordinary.Ch}
    if ($early.kind -cne 'step' -or $early.status -cne 'OK') { throw 'DF100_INVALID_OBSERVATION' }
    Write-Row $trusted @{kind='associate';pid=$ordinary.P.Id;channel=$ordinary.Ch}
    $evaluation=Read-Row $trusted
    if ($evaluation.kind -cne 'evaluate' -or $evaluation.argv[0] -cne 'integer-data-review') { throw 'DF100_EVAL_OFFER' }
    $evalProc=Start-Child 'product' ([string[]]$evaluation.argv)
    $evalProc.P.StandardInput.Close()
    $observed=Bytes $evalProc
    Write-Row $trusted @{kind='observed';stdout_b64=$observed.stdout_b64;exit=$observed.exit}
    $receipt=Read-Row $trusted
    if ($receipt.kind -cne 'associated' -or $receipt.revision -ne 1) { throw 'DF100_ASSOCIATION' }
    Case $ordinary 'close' 'CLOSED'
    $parked=Start-Candidate
    $old=Broker @{kind='park';pid=$parked.P.Id;channel=$parked.Ch}
    if ($old.kind -cne 'parked' -or $old.ticket -cnotmatch '^[0-9a-f]{64}$') { throw 'DF100_TICKET' }
    Finish-Child $parked $true
    Finish-Child $ordinary $true
    $phase='clean-exit'
    $stop=Broker @{kind='shutdown'}
    if ($stop.kind -cne 'shutdown' -or $stop.revision -ne 1) { throw 'DF100_CLEAN_SHUTDOWN' }
    Finish-Child $trusted $false
    if (!$trusted.P.HasExited) { throw 'DF100_A_NOT_EXITED' }
    $phase='fresh-reopen'
    $trusted=Start-Child 'broker-b'
    $hello=Read-Row $trusted
    if ($hello.kind -cne 'broker-ready' -or $hello.pid -ne $trusted.P.Id -or $trusted.P.Id -eq $aPid -or $trusted.P.HasExited) { throw 'DF100_B_READY' }
    $fresh=Start-Candidate
    if ($fresh.P.Id -in @($ordinary.P.Id,$parked.P.Id)) { throw 'DF100_FRESH_PID' }
    Write-Row $fresh @{kind='probe'}
    $acl=Read-Row $fresh
    if ($acl.kind -cne 'acl' -or $acl.root_add_denied -ne $true -or $acl.db_read_denied -ne $true -or
        $acl.db_write_denied -ne $true -or $acl.head_read_denied -ne $true -or $acl.head_write_denied -ne $true) { throw 'DF100_PROTECTED_ACCESS' }
    Case $fresh 'reopen' 'OPEN'
    $negative=Broker @{kind='check-negative';pid=$fresh.P.Id;channel=$fresh.Ch;old_ticket=$old.ticket}
    if ($negative.kind -cne 'step' -or $negative.status -cne 'OK') { throw 'DF100_NEGATIVE' }
    $phase='installed-reopened-read'
    foreach($change in @($true,$false)) {
        $reader=Start-Child 'product' @('synthetic-project-verdict-readback','--project-id','synthetic-project',
            '--occurrence-id',$receipt.occurrence,'--expected-envelope-sha256',$receipt.envelope_sha256,'--stdin')
        $readOffer=Read-Row $reader
        if ($readOffer.schema -cne 'SYNTHETIC-PROJECT-VERDICT-READ/1' -or $readOffer.occurrence -cne $receipt.occurrence -or
            $readOffer.project_id -cne 'synthetic-project') { throw 'DF100_READ_OFFER' }
        $wire=Broker @{kind='read';pid=$fresh.P.Id;reader_pid=$reader.P.Id;channel=$fresh.Ch;request=$readOffer;tamper=$change}
        if($wire.kind -cne 'envelope') { throw 'DF100_ENVELOPE' }
        Raw-Input $reader $wire.wire_b64
        $reply=Bytes $reader $change
        if ($change) {
            if ($reply.exit -ne 2) { throw 'DF100_TAMPER_DENIAL' }
        } elseif ($reply.exit -ne 0 -or $reply.stdout_b64 -cne $wire.wire_b64) { throw 'DF100_REOPEN_BYTES' }
    }
    $phase='pending-no-replay'
    $result=Broker @{kind='finish';pid=$fresh.P.Id;channel=$fresh.Ch;expected_verdict_sha256=$receipt.verdict_sha256;expected_envelope_sha256=$receipt.envelope_sha256}
    if ($result.kind -cne 'report' -or $result.status -cne 'PASS_INSTALLED_SYNTHETIC_PROJECT_VERDICT') { throw 'DF100_REPORT' }
    Finish-Child $trusted $false
    Finish-Child $fresh $true
    $result['source_free']= $true
    $result['ordinary_protected_access_denied']=$true
    $result['same_install_after_broker_restart']=$true
    $result['actual_prior_broker_exited']=$true
    $result['genuine_installed_tamper_denied']=$true
    $report=ConvertTo-Json -InputObject $result -Depth 4 -Compress
    $passed=$true
} catch {
    $failure=$_.Exception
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
                if (!$handle.P.WaitForExit(10000)) { throw 'DF100_STOP_CLEANUP' }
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
                if (Test-Path -LiteralPath $expectedProfile) { throw 'DF100_UNOWNED_PROFILE' }
            } else {
                if ($matchesProfile.Count -ne 1 -or $matchesProfile[0].SID -cne $account.SID.Value -or
                    $matchesProfile[0].Special -ne $false -or $matchesProfile[0].Loaded -ne $false -or
                    $matchesProfile[0].LocalPath -ine $expectedProfile) { throw 'DF100_AMBIGUOUS_PROFILE' }
                $profile = Get-Item -LiteralPath $expectedProfile -Force
                if (!$profile.PSIsContainer -or ($profile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                    throw 'DF100_UNSAFE_PROFILE'
                }
                Remove-CimInstance -InputObject $matchesProfile[0] -OperationTimeoutSec 4
                if ((Test-Path -LiteralPath $expectedProfile) -or
                    @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
                    throw 'DF100_PROFILE_CLEANUP'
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
if (!$cleanupOk) { throw 'DF100_CLEANUP_HOLD' }
if (!$passed) { throw ('DF100_HOLD:'+$phase+':'+$failureCode+':'+$reason) }
Write-Output "DF100_NATIVE_WINDOWS $report"
