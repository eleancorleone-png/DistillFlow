param([Parameter(Mandatory)][string]$PythonExe)
$ErrorActionPreference = 'Stop'
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne 'refs/heads/work/w02-protected-synthetic-project-reopen-098' -or
    $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$') { throw 'DF098_HOST_GUARD' }
$repository = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
if ((& git -C $repository rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF098_SOURCE' }
$driver = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'check_protected_synthetic_project_098.py')
if ($PythonExe -notmatch '^[A-Za-z]:\\' -or [IO.Path]::GetFileName($PythonExe) -ine 'python.exe') { throw 'DF098_PYTHON' }
$python = Get-Item -LiteralPath $PythonExe
foreach ($item in @($driver,$python)) {
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF098_INPUT' }
}
# Native disposable-account and isolated-profile primitives derived from the fixed 094 witness.
$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$users = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$runner = [Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]::new($runner)).IsInRole($admin)) {
    throw 'DF098_ORDINARY_ACCOUNT_PROVISION_HOLD'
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


function Start-Child([string]$Mode) {
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $python.FullName
    $start.UseShellExecute = $false
    $start.WorkingDirectory = $scratch
    $start.RedirectStandardInput = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.StandardInputEncoding = [Text.UTF8Encoding]::new($false)
    if ($Mode -ceq 'candidate') {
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
    $boot = @{candidate_sid=$account.SID.Value;broker_sid=$runner.User.Value;protected=$protected}
    if ($Mode -ceq 'broker') { $boot.repository = $repository }
    $start.Environment['DF098_TEST_BOOT'] = ConvertTo-Json -InputObject $boot -Compress
    if (($start.FileName.Length + $entry.Length + 64) -gt 900) { throw 'DF098_SHORT_COMMAND' }
    foreach ($arg in @('-I','-B','-S',$entry,$Mode)) { $start.ArgumentList.Add($arg) }
    $proc = [Diagnostics.Process]::new()
    $proc.StartInfo = $start
    if (!$proc.Start()) { $proc.Dispose(); throw 'DF098_START' }
    $handle = [pscustomobject]@{P=$proc; Err=$proc.StandardError.ReadToEndAsync(); Ch=[Guid]::NewGuid().ToString('N')}
    $procs.Add($handle)
    return $handle
}
function Read-Row($Handle) {
    $pending = $Handle.P.StandardOutput.ReadLineAsync()
    if (!$pending.Wait(30000)) { throw 'DF098_TIMEOUT' }
    $row = $pending.GetAwaiter().GetResult()
    if (!$row -or $row.Length -gt 4096) {
        if ($Handle.Err.IsCompleted) {
            $safe = $Handle.Err.GetAwaiter().GetResult().Trim()
            if ($safe -cmatch '\ADF098_WITNESS_HOLD:[a-zA-Z0-9_]{1,90}\z') { $script:reason = $safe }
        }
        throw 'DF098_BOUNDED_ROW'
    }
    ConvertFrom-Json -InputObject $row -AsHashtable
}
function Write-Row($Handle,[hashtable]$Message) {
    $json = ConvertTo-Json -InputObject $Message -Depth 7 -Compress
    if ($json.Length -gt 4000) { throw 'DF098_BOUNDED_REQUEST' }
    $Handle.P.StandardInput.WriteLine($json)
    $Handle.P.StandardInput.Flush()
}
function Finish-Child($Handle, [bool]$Stop) {
    if ($Stop) { Write-Row $Handle @{kind='stop'} }
    $Handle.P.StandardInput.Close()
    if (!$Handle.P.WaitForExit(30000) -or !$Handle.Err.Wait(30000)) { throw 'DF098_EXIT_TIMEOUT' }
    if ($Handle.P.ExitCode -ne 0 -or $Handle.Err.GetAwaiter().GetResult()) { throw 'DF098_EXIT_STATUS' }
}
function Start-Candidate {
    $child = Start-Child 'candidate'
    $hello = Read-Row $child
    if ($hello.kind -cne 'hello' -or $hello.pid -ne $child.P.Id -or
        $hello.ordinary -ne $true -or $hello.elevated -ne $false -or $child.P.HasExited) {
        throw 'DF098_CANDIDATE_IDENTITY'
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
    if ($offer.kind -cne 'offer' -or $Peer.P.HasExited) { throw 'DF098_OFFER' }
    Write-Row $Peer $offer
    $request = Read-Row $Peer
    if ($request.kind -cne 'request' -or $Peer.P.HasExited) { throw 'DF098_REQUEST' }
    $reply = Broker @{kind='dispatch';pid=$Peer.P.Id;channel=$Peer.Ch;request=$request.request}
    if ($reply.kind -cne 'step' -or $reply.case -cne $Name -or $reply.status -cne $Expected) { throw 'DF098_STEP' }
}
function Host-Step([string]$Name) {
    $check = Broker @{kind=$Name}
    if ($check.kind -cne 'step' -or $check.case -cne $Name -or $check.status -cne 'OK') { throw 'DF098_HOST_STEP' }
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
        throw 'DF098_TEMP_SID_PROVISION_HOLD'
    }
    $phase = 'profile'
    $usersRoot = Get-Item -LiteralPath (Join-Path ($env:SystemDrive + '\') 'Users')
    if (!$usersRoot.PSIsContainer -or ($usersRoot.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'DF098_PROFILE_ROOT'
    }
    $plannedProfile = Join-Path $usersRoot.FullName $userName
    $filter = "SID = '$($account.SID.Value)'"
    if ((Test-Path -LiteralPath $plannedProfile) -or
        @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
        throw 'DF098_PREEXISTING_PROFILE'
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
    $phase='broker'
    $trusted=Start-Child 'broker'
    if ((Read-Row $trusted).kind -cne 'broker-ready') { throw 'DF098_READY' }
    $phase='create'
    $first=Start-Candidate
    Case $first 'create' 'OPEN'
    $phase='second-writer'
    $rival=Start-Candidate
    Case $rival 'rival' 'HOLD'
    Finish-Child $rival $true
    Case $first 'close' 'CLOSED'
    Finish-Child $first $true
    Host-Step 'snapshot'
    $phase='access-reopen-cas'
    $second=Start-Candidate
    Write-Row $second @{kind='probe'}
    $acl=Read-Row $second
    if ($acl.kind -cne 'acl' -or $acl.root_add_denied -ne $true -or $acl.db_read_denied -ne $true -or
        $acl.db_write_denied -ne $true -or $acl.head_read_denied -ne $true -or $acl.head_write_denied -ne $true) {
        throw 'DF098_PROTECTED_ACCESS'
    }
    if ((Broker @{kind='acl';ordinary_proof=$true}).status -cne 'OK') { throw 'DF098_AUDIT_ACL' }
    Case $second 'reopen' 'OPEN'
    Case $second 'stale' 'HOLD'
    Case $second 'cas' 'UPDATED'
    Case $second 'close' 'CLOSED'
    Finish-Child $second $true
    $phase='old-closed-store'
    Host-Step 'substitute'
    $prior=Start-Candidate
    Case $prior 'old' 'HOLD'
    Finish-Child $prior $true
    Host-Step 'restore-test'
    $phase='wrong-scope'
    Host-Step 'wrong-peer'
    $wrong=Start-Candidate
    if ((Broker @{kind='wrong-path';pid=$wrong.P.Id;channel=$wrong.Ch}).status -cne 'OK') { throw 'DF098_PATH' }
    Case $wrong 'wrong-project' 'HOLD'
    Finish-Child $wrong $true
    $phase='pending'
    $uncertain=Start-Candidate
    Case $uncertain 'fault-open' 'OPEN'
    Case $uncertain 'fault' 'HOLD'
    Case $uncertain 'fault-replay' 'HOLD'
    Finish-Child $uncertain $true
    $again=Start-Candidate
    Case $again 'pending' 'HOLD'
    Finish-Child $again $true
    $phase='revoked-prior-ticket'
    $revoked=Start-Candidate
    Case $revoked 'revoked' 'HOLD' $true
    Finish-Child $revoked $true
    $phase='report'
    $receipt=Broker @{kind='finish'}
    if ($receipt.kind -cne 'report' -or $receipt.status -cne 'PASS_SYNTHETIC_NATIVE' -or
        $receipt.broker_restart_proved -ne $false -or $receipt.formal_acceptance -ne $false) { throw 'DF098_REPORT' }
    Finish-Child $trusted $false
    $report=ConvertTo-Json -InputObject $receipt -Depth 4 -Compress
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
                if (!$handle.P.WaitForExit(10000)) { throw 'DF098_STOP_CLEANUP' }
            }
        } catch { $cleanupOk=$false }
        $handle.P.Dispose()
    }
    if ($null -ne $expectedProfile -and $null -ne $account) {
        try {
            for ($i = 1; $i -le 5; $i++) {
                $matchesProfile = @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4)
                if ($matchesProfile.Count -ne 1 -or !$matchesProfile[0].Loaded) { break }
                Start-Sleep -Milliseconds 400
            }
            if ($matchesProfile.Count -eq 0) {
                if (Test-Path -LiteralPath $expectedProfile) { throw 'DF098_UNOWNED_PROFILE' }
            } else {
                if ($matchesProfile.Count -ne 1 -or $matchesProfile[0].SID -cne $account.SID.Value -or
                    $matchesProfile[0].Special -ne $false -or $matchesProfile[0].Loaded -ne $false -or
                    $matchesProfile[0].LocalPath -ine $expectedProfile) { throw 'DF098_AMBIGUOUS_PROFILE' }
                $profile = Get-Item -LiteralPath $expectedProfile -Force
                if (!$profile.PSIsContainer -or ($profile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                    throw 'DF098_UNSAFE_PROFILE'
                }
                Remove-CimInstance -InputObject $matchesProfile[0] -OperationTimeoutSec 4
                if ((Test-Path -LiteralPath $expectedProfile) -or
                    @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
                    throw 'DF098_PROFILE_CLEANUP'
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
if (!$cleanupOk) { throw 'DF098_CLEANUP_HOLD' }
if (!$passed) { throw ('DF098_HOLD:'+$phase+':'+$failureCode+':'+$reason) }
Write-Output "DF098_NATIVE_WINDOWS $report"
