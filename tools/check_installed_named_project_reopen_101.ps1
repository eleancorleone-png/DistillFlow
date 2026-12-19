param([Parameter(Mandatory)][string]$PythonExe,[Parameter(Mandatory)][string]$BundlePath,[Parameter(Mandatory)][string]$ExpectedBundleSha256,[Parameter(Mandatory)][string]$PackageLabel)
$ErrorActionPreference = 'Stop'
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne 'refs/heads/work/v1-installed-local-project-reopen-101' -or
    $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$') { throw 'DF101_HOST_GUARD' }
$repository = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
if ((& git -C $repository rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF101_SOURCE' }
$driver = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'check_installed_named_project_reopen_101.py')
if ($PythonExe -notmatch '^[A-Za-z]:\\' -or [IO.Path]::GetFileName($PythonExe) -ine 'python.exe') { throw 'DF101_PYTHON' }
$python = Get-Item -LiteralPath $PythonExe
foreach ($item in @($driver,$python)) {
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF101_INPUT' }
}
$bundle = Get-Item -LiteralPath $BundlePath
$installer = Get-Item -LiteralPath (Join-Path $repository 'tools\bundle_installer.py')
if ($ExpectedBundleSha256 -cnotmatch '^[0-9a-f]{64}$' -or $bundle.PSIsContainer -or
    ($bundle.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $bundle.Length -gt 1572864 -or
    (Get-FileHash -LiteralPath $bundle.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $ExpectedBundleSha256 -or
    ((& git -C $repository hash-object --no-filters $installer.FullName) -cne '024e02d6a50a38060976c290c11bd53efddc83fe')) {
    throw 'DF101_PACKAGE_PIN'
}
$checkoutAcl=$null
# Native disposable-account and isolated-profile primitives derived from the fixed 094 witness.
$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$users = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$runner = [Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]::new($runner)).IsInRole($admin)) {
    throw 'DF101_ORDINARY_ACCOUNT_PROVISION_HOLD'
}
$secret = [Security.SecureString]::new()
$random = [byte[]]::new(40)
$nonce = [guid]::NewGuid().ToString('N')
$userName = 'dfci-' + $nonce.Substring(0, 14)
$root = Join-Path ($env:SystemDrive + '\') ('dfci-' + $nonce)
$account = $null
$procs = [Collections.Generic.List[object]]::new()
$reason = 'NONE'
$diagnostic = 'DIAGNOSTIC_NOT_COLLECTED'
$clientOutcome = 'CLIENT_UNKNOWN'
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


function Lock-InstalledTree([string]$Path) {
    $pending=[Collections.Generic.Stack[string]]::new()
    $pending.Push($Path)
    $count=0
    while ($pending.Count) {
        $item=Get-Item -LiteralPath ($pending.Pop()) -Force
        if ((++$count) -gt 1024 -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'DF101_INSTALL_UNSAFE_TREE'
        }
        if ($item.PSIsContainer) {
            Set-PrivateDirectory $item.FullName 'ReadAndExecute' $inherit
            foreach ($child in (Get-ChildItem -LiteralPath $item.FullName -Force)) { $pending.Push($child.FullName) }
        } else {
            $acl=[Security.AccessControl.FileSecurity]::new()
            $acl.SetOwner($runner.User)
            $acl.SetAccessRuleProtection($true,$false)
            foreach ($sid in @($admin,$system,$runner.User)) {
                $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','Allow'))
            }
            $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($account.SID,'ReadAndExecute','Allow'))
            Set-Acl -LiteralPath $item.FullName -AclObject $acl
        }
        $check=Get-Acl -LiteralPath $item.FullName
        if (!$check.AreAccessRulesProtected -or $check.GetOwner([Security.Principal.SecurityIdentifier]).Value -cne $runner.User.Value) {
            throw 'DF101_INSTALL_LOCK'
        }
    }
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
    $boot = @{candidate_sid=$account.SID.Value;broker_sid=$runner.User.Value;protected=$protected; checkout_probe=(Join-Path $repository 'preview\launch.py'); inputs=$inputs; scratch=$scratch; source_commit=$env:GITHUB_SHA; bundle_sha256=$ExpectedBundleSha256; product_argv=$ProductArgv; package_label=$PackageLabel}
    if ($Mode -cnotin @('candidate','product')) { $boot.repository = $repository }
    $start.Environment['DF101_TEST_BOOT'] = ConvertTo-Json -InputObject $boot -Compress
    if (($start.FileName.Length + $entry.Length + 64) -gt 900) { throw 'DF101_SHORT_COMMAND' }
    foreach ($arg in @('-I','-B','-S',$entry,$Mode)) { $start.ArgumentList.Add($arg) }
    $proc = [Diagnostics.Process]::new()
    $proc.StartInfo = $start
    if (!$proc.Start()) { $proc.Dispose(); throw 'DF101_START' }
    $handle = [pscustomobject]@{P=$proc; Err=$proc.StandardError.ReadToEndAsync(); Ch=[Guid]::NewGuid().ToString('N')}
    $procs.Add($handle)
    return $handle
}
function Read-Row($Handle) {
    $pending = $Handle.P.StandardOutput.ReadLineAsync()
    if (!$pending.Wait(60000)) { throw 'DF101_TIMEOUT' }
    $row = $pending.GetAwaiter().GetResult()
    if (!$row -or $row.Length -gt 12288) {
        if ($Handle.Err.IsCompleted) {
            $safe = $Handle.Err.GetAwaiter().GetResult().Trim()
            if ($safe -cmatch '\ADF101_WITNESS_HOLD:[a-zA-Z0-9_]{1,90}\z') { $script:reason = $safe }
        }
        throw 'DF101_BOUNDED_ROW'
    }
    ConvertFrom-Json -InputObject $row -AsHashtable
}
function Write-Row($Handle,[hashtable]$Message) {
    $json = ConvertTo-Json -InputObject $Message -Depth 7 -Compress
    if ($json.Length -gt 12000) { throw 'DF101_BOUNDED_REQUEST' }
    $Handle.P.StandardInput.WriteLine($json)
    $Handle.P.StandardInput.Flush()
}

function Product-Result($Handle,[bool]$Allow) {
    $pending=$Handle.P.StandardOutput.ReadToEndAsync()
    if (!$pending.Wait(35000) -or !$Handle.P.WaitForExit(35000) -or !$Handle.Err.Wait(10000)) { throw 'DF101_PRODUCT_TIMEOUT' }
    $stdout=$pending.GetAwaiter().GetResult()
    $stderr=$Handle.Err.GetAwaiter().GetResult()
    if ($Handle.P.ExitCode -eq 2 -and $stdout -ceq '' -and $stderr.TrimEnd() -ceq 'LOCAL_PROJECT_UNAVAILABLE') {
        $script:clientOutcome='CLIENT_GENERIC_HOLD'
    } else { $script:clientOutcome='CLIENT_OTHER' }
    if ($stderr.TrimEnd() -cmatch '\ADF101_WITNESS_HOLD:[a-zA-Z0-9_]{1,90}\z') {
        $script:reason=$stderr.TrimEnd()
    }
    if (!$Allow) {
        if ($Handle.P.ExitCode -ne 2 -or $stdout -cne '' -or $stderr.TrimEnd() -cne 'LOCAL_PROJECT_UNAVAILABLE') {
            throw 'DF101_EXPECTED_DENIAL'
        }
        return
    }
    if ($Handle.P.ExitCode -ne 0 -or $stderr -or !$stdout -or $stdout.Length -gt 1024) { throw 'DF101_PRODUCT_WIRE' }
    $row=ConvertFrom-Json -InputObject $stdout -AsHashtable
    if (!$row -or $row.Count -ne 3 -or !$row.Contains('project_id') -or !$row.Contains('name') -or
        !$row.Contains('revision') -or ($row.revision -isnot [int] -and $row.revision -isnot [long])) {
        throw 'DF101_PRODUCT_METADATA_ONLY'
    }
    $script:clientOutcome='CLIENT_METADATA'
    return $row
}
function Finish-Child($Handle, [bool]$Stop) {
    if ($Stop) { Write-Row $Handle @{kind='stop'} }
    $Handle.P.StandardInput.Close()
    if (!$Handle.P.WaitForExit(30000) -or !$Handle.Err.Wait(30000)) { throw 'DF101_EXIT_TIMEOUT' }
    if ($Handle.P.ExitCode -ne 0 -or $Handle.Err.GetAwaiter().GetResult()) { throw 'DF101_EXIT_STATUS' }
}
function Start-Candidate {
    $child = Start-Child 'candidate'
    $hello = Read-Row $child
    if ($hello.kind -cne 'hello' -or $hello.pid -ne $child.P.Id -or
        $hello.ordinary -ne $true -or $hello.elevated -ne $false -or $child.P.HasExited) {
        throw 'DF101_CANDIDATE_IDENTITY'
    }
    $child
}

function Start-Observer {
    $child = Start-Child 'broker'
    $hello=Read-Row $child
    if ($hello.kind -cne 'broker-ready' -or $hello.pid -ne $child.P.Id -or $child.P.HasExited) {
        throw 'DF101_OBSERVER_IDENTITY'
    }
    return $child
}
function Observer($Handle,[hashtable]$Req) {
    Write-Row $Handle $Req
    Read-Row $Handle
}
function Probe($Handle,[string]$Identity) {
    Write-Row $Handle @{kind='probe';project_id=$Identity}
    $acl=Read-Row $Handle
    if ($acl.kind -cne 'acl' -or $acl.root_add_denied -ne $true -or $acl.project_add_denied -ne $true -or
        $acl.db_read_denied -ne $true -or $acl.db_write_denied -ne $true -or
        $acl.head_read_denied -ne $true -or $acl.head_write_denied -ne $true) { throw 'DF101_PROTECTED_ACCESS' }
}
function Collect-Diagnostic($Handle,[string]$Identity) {
    $script:diagnostic='DIAGNOSTIC_UNAVAILABLE'
    if ($null -eq $Handle -or $Handle.P.HasExited) { return }
    try {
        $row=Observer $Handle @{kind='diagnose';project_id=$Identity}
        $keys=@('root','project','guard','pending','head','sqlite')
        if ($row.kind -cne 'diagnostic' -or $row.Count -ne 7) { return }
        $bits=foreach ($key in $keys) {
            if ($row[$key] -isnot [bool]) { return }
            $key+'='+[int]$row[$key]
        }
        $script:diagnostic=($bits -join ',')
    } catch { }
}
function Local-Case($PeerObserver,[int]$ObserverPid,[string]$Channel,[string]$Operation,[string]$Identity,[string]$Name,
                    [bool]$Allow,[string]$ObserverProject=$Identity,[string]$ObserverName=$Name) {
    $argv=@('local-project',$Operation,'--project-id',$Identity,'--channel',$Channel,
            '--broker-pid',[string]$ObserverPid,'--broker-sid',$runner.User.Value)
    if ($Operation -ceq 'create') { $argv+=@('--name',$Name) }
    $script:clientOutcome='CLIENT_UNKNOWN'
    $client=Start-Child 'product' $argv
    if ($client.P.HasExited) { throw 'DF101_CLIENT_BEFORE_SCOPE' }
    if ($null -ne $PeerObserver) {
        if ($PeerObserver.P.Id -ne $ObserverPid -or $PeerObserver.P.HasExited) { throw 'DF101_OBSERVER_BEFORE_SCOPE' }
        $binding=@{kind='serve';operation=$Operation;project_id=$ObserverProject;
                    channel=$Channel;expected_client_pid=$client.P.Id;
                    expected_client_start=[long]($client.P.StartTime.ToFileTimeUtc())}
        if ($Operation -ceq 'create') { $binding['name']=$ObserverName }
        Write-Row $PeerObserver $binding
    }
    $client.P.StandardInput.Close()
    if ($null -ne $PeerObserver) {
        $result=Read-Row $PeerObserver
        if ($result.kind -cne 'served' -or $result.ok -ne $Allow -or $PeerObserver.P.HasExited) {
            if ($result.reason -cmatch '\A[A-Z0-9_]{1,48}\z') { $script:reason=$result.reason }
            $savedReason=$script:reason
            try { $null=Product-Result $client $Allow } catch { }
            $script:reason=$savedReason
            Collect-Diagnostic $PeerObserver $ObserverProject
            throw 'DF101_OBSERVER_CASE'
        }
    }
    try { $row=Product-Result $client $Allow }
    catch {
        Collect-Diagnostic $PeerObserver $ObserverProject
        throw
    }
    if ($Allow -and ($row.project_id -cne $Identity -or $row.name -cne $Name)) { throw 'DF101_PROJECT_SELECTION' }
    return @{row=$row;pid=$client.P.Id}
}
function Fresh-Channel { [guid]::NewGuid().ToString('N') }
function Fingerprint($Handle,[string]$Identity) {
    $row=Observer $Handle @{kind='pins';project_id=$Identity}
    if ($row.kind -cne 'pins' -or $row.digest -cnotmatch '^[0-9a-f]{64}$') { throw 'DF101_EXPECTED_STORE' }
    return $row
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
        throw 'DF101_TEMP_SID_PROVISION_HOLD'
    }
    $phase = 'profile'
    $usersRoot = Get-Item -LiteralPath (Join-Path ($env:SystemDrive + '\') 'Users')
    if (!$usersRoot.PSIsContainer -or ($usersRoot.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'DF101_PROFILE_ROOT'
    }
    $plannedProfile = Join-Path $usersRoot.FullName $userName
    $filter = "SID = '$($account.SID.Value)'"
    if ((Test-Path -LiteralPath $plannedProfile) -or
        @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
        throw 'DF101_PREEXISTING_PROFILE'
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
    if ($install.kind -cne 'installed' -or $install.source_free -ne $true) { throw 'DF101_INSTALL' }
    if ($PackageLabel -cnotmatch '^distillflow-personal-cloud@0\.[0-9]+\.[0-9]+$') { throw 'DF101_PACKAGE_LABEL' }
    $workspace=Join-Path $scratch 'workspace'
    $installed=Join-Path $workspace $PackageLabel
    Finish-Child $ordinary $true
    $phase='pin-installed-trust-boundary'
    Set-PrivateDirectory $scratch 'ReadAndExecute' $inherit
    Set-PrivateDirectory $workspace 'ReadAndExecute' $inherit
    Lock-InstalledTree $installed
    $ordinary=Start-Candidate

    $from=Start-Observer
    $phase='ordinary-create'
    $idA=[guid]::NewGuid().ToString('D')
    $idB=[guid]::NewGuid().ToString('D')
    $nameA='Cedar' + $nonce.Substring(0,7)
    $nameB='Harbor' + $nonce.Substring(7,7)
    if ($idA -ceq $idB -or $nameA -ceq $nameB) { throw 'DF101_DISTINCT_SELECTIONS' }
    $ca=Local-Case $from $from.P.Id (Fresh-Channel) 'create' $idA $nameA $true
    $cb=Local-Case $from $from.P.Id (Fresh-Channel) 'create' $idB $nameB $true
    Probe $ordinary $idA
    Probe $ordinary $idB
    $phase='duplicate-create'
    $before=Fingerprint $from $idA
    $null=Local-Case $from $from.P.Id (Fresh-Channel) 'create' $idA $nameB $false
    if ((Fingerprint $from $idA).digest -cne $before.digest) { throw 'DF101_OVERWRITE' }
    $phase='ordinary-close'
    $xa=Local-Case $from $from.P.Id (Fresh-Channel) 'close' $idA $nameA $true
    $beforeOld=Fingerprint $from $idA
    $stale=Fresh-Channel
    $oldReopen=Local-Case $from $from.P.Id $stale 'reopen' $idA $nameA $true
    if ((Fingerprint $from $idA).digest -cne $beforeOld.digest) { throw 'DF101_OLD_REOPEN_MUTATION' }
    $xb=Local-Case $from $from.P.Id (Fresh-Channel) 'close' $idB $nameB $true
    if ($xa.row.revision -ne $ca.row.revision -or $xb.row.revision -ne $cb.row.revision -or $oldReopen.row.revision -ne $ca.row.revision -or $ca.row.revision -ne 0 -or $cb.row.revision -ne 0) {
        throw 'DF101_CLOSE_REVISION'
    }
    $oldPid=$from.P.Id
    Finish-Child $from $true
    Finish-Child $ordinary $true
    $phase='stale-authorization'
    if (!$from.P.HasExited -or !$ordinary.P.HasExited) { throw 'DF101_REQUIRED_EXIT' }
    $null=Local-Case $null $oldPid $stale 'reopen' $idA $nameA $false
    $phase='current-authorization-unavailable'
    $current=Start-Observer
    if ($current.P.Id -eq $oldPid) { throw 'DF101_FRESH_OBSERVER' }
    $null=Local-Case $null $current.P.Id (Fresh-Channel) 'reopen' $idA $nameA $false
    $beforeA=Fingerprint $current $idA
    $beforeB=Fingerprint $current $idB
    $phase='wrong-project'
    $null=Local-Case $current $current.P.Id (Fresh-Channel) 'reopen' $idA $nameA $false $idB
    if ((Fingerprint $current $idA).digest -cne $beforeA.digest -or (Fingerprint $current $idB).digest -cne $beforeB.digest) {
        throw 'DF101_WRONG_SELECTION_EFFECT'
    }
    $phase='fresh-explicit-reopen'
    $ra=Local-Case $current $current.P.Id (Fresh-Channel) 'reopen' $idA $nameA $true
    $rb=Local-Case $current $current.P.Id (Fresh-Channel) 'reopen' $idB $nameB $true
    if ($ra.pid -in @($ca.pid,$cb.pid,$xa.pid,$xb.pid,$oldReopen.pid) -or $rb.pid -in @($ca.pid,$cb.pid,$xa.pid,$xb.pid,$oldReopen.pid,$ra.pid) -or
        $ra.row.revision -ne $ca.row.revision -or $rb.row.revision -ne $cb.row.revision) { throw 'DF101_REOPEN_IDENTITY' }
    if ((Fingerprint $current $idA).digest -cne $beforeA.digest -or
        (Fingerprint $current $idB).digest -cne $beforeB.digest) {
        throw 'DF101_REOPEN_MUTATED_PROTECTED_STATE'
    }
    $pin=Observer $current @{kind='verify-install'}
    if ($pin.kind -cne 'install-verified' -or $pin.unchanged -ne $true) { throw 'DF101_SAME_INSTALLED_BYTES' }
    Finish-Child $current $true
    $report=ConvertTo-Json -InputObject @{
        status='PASS_INSTALLED_NAMED_PROJECT_REOPEN'; source_free=$true; ordinary_unelevated=$true;
        protected_root_acl_denied=$true; protected_head_and_revision_store_unchanged_after_reopen=$true; same_installed_bytes=$true; prior_observer_exited=$true;
        selected_project_count=2; reopened_metadata_only_count=2; fresh_installed_processes=$true;
        stale_reopen_denied=$true; unavailable_reopen_denied=$true; wrong_project_denied=$true;
        duplicate_create_denied_no_overwrite=$true
    } -Compress
    $passed=$true

} catch {
    $failure=$_.Exception
    if ($script:reason -ceq 'NONE' -and $failure.Message -cmatch '\ADF101_[A-Z0-9_]{1,90}\z') {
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
                if (!$handle.P.WaitForExit(10000)) { throw 'DF101_STOP_CLEANUP' }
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
                if (Test-Path -LiteralPath $expectedProfile) { throw 'DF101_UNOWNED_PROFILE' }
            } else {
                if ($matchesProfile.Count -ne 1 -or $matchesProfile[0].SID -cne $account.SID.Value -or
                    $matchesProfile[0].Special -ne $false -or $matchesProfile[0].Loaded -ne $false -or
                    $matchesProfile[0].LocalPath -ine $expectedProfile) { throw 'DF101_AMBIGUOUS_PROFILE' }
                $profile = Get-Item -LiteralPath $expectedProfile -Force
                if (!$profile.PSIsContainer -or ($profile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                    throw 'DF101_UNSAFE_PROFILE'
                }
                Remove-CimInstance -InputObject $matchesProfile[0] -OperationTimeoutSec 4
                if ((Test-Path -LiteralPath $expectedProfile) -or
                    @(Get-CimInstance -ClassName Win32_UserProfile -Filter $filter -OperationTimeoutSec 4).Count) {
                    throw 'DF101_PROFILE_CLEANUP'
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
if (!$cleanupOk) { throw 'DF101_CLEANUP_HOLD' }
if (!$passed) { throw ('DF101_HOLD:'+$phase+':'+$failureCode+':'+$reason+':'+$clientOutcome+':'+$diagnostic) }
Write-Output "DF101_NATIVE_WINDOWS $report"
