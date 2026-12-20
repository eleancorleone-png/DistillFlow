param([Parameter(Mandatory)][string]$PythonExe)
$ErrorActionPreference='Stop'
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_RUN_ATTEMPT -cne '1' -or
    $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne 'refs/heads/work/w11-sealed-third-reader-137') { throw 'DF137_HOST_GUARD' }
$repo=(Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
if ((& git -C $repo rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF137_PINNED_HEAD' }
$python=Get-Item -LiteralPath $PythonExe
if ($python.PSIsContainer -or ($python.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
    $python.Name -ine 'python.exe') { throw 'DF137_TOOL' }
$anchor=Split-Path -Qualifier $env:SystemRoot
if ($anchor -cnotmatch '^[A-Za-z]:$') { throw 'DF137_FIXED_SYSTEM_DRIVE' }
$admin=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$users=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$runner=[Security.Principal.WindowsIdentity]::GetCurrent()
if (!([Security.Principal.WindowsPrincipal]::new($runner)).IsInRole($admin)) { throw 'DF137_BROKER' }
$guid=[Guid]::NewGuid().ToString('N')
$root=Join-Path ($anchor+'\') ('df137-'+$guid)
$roles=[ordered]@{}
$phase='role_provision'
$reason='NOT_RUN'
$firstBusiness=$false
$ready=$false
$denied=$false
$bound=$false
$custodianExited=$false
$framing=$false
$eof=$false
$approved=$false
$clean=$true
$receivedDigest=$null
$sealed=$false
$staleRefused=$false
$readbackVerified=$false
$rightsVerified=$false
$custody=$null
$occurrence=[Guid]::NewGuid().ToString('N')
$staleOccurrence=[Guid]::NewGuid().ToString('N')
if ($occurrence -ceq $staleOccurrence) { throw 'DF137_OCCURRENCE_COLLISION' }
$ownedRoot=$false
$allowedStages='^[A-Z_]{1,70}$'

function Set-DF137Dacl($Path,[string]$Rights,$Sids,$Inherit) {
    $acl=[Security.AccessControl.DirectorySecurity]::new()
    $acl.SetOwner($runner.User)
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($sid in @($runner.User,$admin,$system)) {
        $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl',$Inherit,'None','Allow'))
    }
    foreach ($sid in $Sids) {
        $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,$Rights,$Inherit,'None','Allow'))
    }
    Set-Acl -LiteralPath $Path -AclObject $acl
}

function Use-DF137Role($Role,[string]$Other,[string]$Mode=$Role.Role,[string]$Want=$occurrence,[string]$ReceiptId='none') {
    if ($Role.Process) {
        if (!$Role.Process.HasExited) { throw 'DF137_PREVIOUS_ROLE_ACTIVE' }
        $Role.Process.Dispose()
        $Role.Process=$null
    }
    $s=[Diagnostics.ProcessStartInfo]::new()
    $s.FileName=$python.FullName
    $s.UseShellExecute=$false
    $s.WorkingDirectory=$Role.Local
    $s.RedirectStandardInput=$true
    $s.RedirectStandardOutput=$true
    $s.RedirectStandardError=$true
    $s.LoadUserProfile=$true
    $s.Domain=$env:COMPUTERNAME
    $s.UserName=$Role.Name
    $s.Password=$Role.Secret
    $s.Environment.Clear()
    foreach ($key in @('SystemRoot','WINDIR','GITHUB_ACTIONS','RUNNER_ENVIRONMENT','GITHUB_REPOSITORY','GITHUB_REF','GITHUB_RUN_ATTEMPT')) {
        $s.Environment[$key]=[Environment]::GetEnvironmentVariable($key)
    }
    foreach ($key in @('USERPROFILE','LOCALAPPDATA','APPDATA','TEMP','TMP')) { $s.Environment[$key]=$Role.Local }
    foreach ($arg in @('-I','-B','-S',$probe,$Mode,('df137-'+$guid),$Role.Account.SID.Value,$Other,$custody,$Want,$ReceiptId)) {
        $s.ArgumentList.Add([string]$arg)
    }
    if ((($s.ArgumentList | ForEach-Object Length | Measure-Object -Sum).Sum+$python.FullName.Length) -gt 900) { throw 'DF137_ARGUMENT_BOUND' }
    $p=[Diagnostics.Process]::new()
    $p.StartInfo=$s
    try { if (!$p.Start()) { throw 'DF137_PROCESS_START' } } catch { $p.Dispose(); throw }
    $Role.Process=$p
    $Role.Errors=$p.StandardError.ReadToEndAsync()
    if (!$p.SafeHandle -or $p.SafeHandle.IsInvalid) { throw 'DF137_PROCESS_HANDLE' }
}

function Read-DF137Role($Role,[string]$Expected,[int]$Timeout=15000) {
    $result=$Role.Process.StandardOutput.ReadLineAsync()
    if (!$result.Wait($Timeout)) { throw 'DF137_ROLE_TIMEOUT' }
    $line=$result.GetAwaiter().GetResult()
    if (!$line -or $line.Length -gt 512) { throw 'DF137_ROLE_WIRE' }
    $payload=ConvertFrom-Json -InputObject $line -AsHashtable
    if ($payload.status -ceq 'HOLD' -and $payload.stage -cmatch $allowedStages -and
        $payload.winerror -is [ValueType] -and $payload.winerror -ge 0 -and $payload.winerror -le 65535) {
        $script:reason="ROLE_$($Role.Role.ToUpperInvariant())_$($payload.stage)_WIN$($payload.winerror)"
        throw 'DF137_ROLE_HOLD'
    }
    if ($payload.status -cne $Expected) { throw 'DF137_ROLE_STAGE' }
    return $payload
}

function Wait-DF137Role($Role) {
    if (!$Role.Process.WaitForExit(7000) -or !$Role.Errors.Wait(2000)) { throw 'DF137_ROLE_TERMINAL' }
    if ($Role.Process.ExitCode -ne 0 -or $Role.Errors.GetAwaiter().GetResult() -or
        $Role.Process.StandardOutput.ReadToEnd()) { throw 'DF137_ROLE_TERMINAL' }
}

try {
    $allSids=@()
    foreach ($role in @('server','candidate','wrong')) {
        $name='d137'+$role.Substring(0,1)+$guid.Substring(0,12)
        $account=$null
        $record=[pscustomobject]@{Role=$role;Name=$name;Secret=$null;Account=$null;Process=$null;Errors=$null;Local=$null;Profile=$null}
        $roles[$role]=$record
        $secret=[Security.SecureString]::new()
        $record.Secret=$secret
        $bytes=[byte[]]::new(40)
        try {
            [Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
            $set='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
            foreach ($char in ('Aa8!'.ToCharArray())) { $secret.AppendChar($char) }
            foreach ($byte in $bytes) { $secret.AppendChar($set[$byte % $set.Length]) }
            $secret.MakeReadOnly()
        } finally { [Array]::Clear($bytes,0,$bytes.Length) }
        if (Get-LocalUser -Name $name -ErrorAction SilentlyContinue) { throw 'DF137_ACCOUNT_OCCUPIED' }
        $account=New-LocalUser -Name $name -Password $secret -Description 'Disposable hosted synthetic DF137' -AccountExpires (Get-Date).AddHours(1)
        $record.Account=$account
        if (!(Get-LocalGroupMember -SID $users | Where-Object {$_.SID.Value -eq $account.SID.Value})) {
            Add-LocalGroupMember -SID $users -Member $account
        }
        if ($account.SID.Value -cnotmatch '^S-1-5-21(?:-\d+){4}$' -or $account.SID.Value -in $allSids -or
            $account.SID.Value -eq $runner.User.Value -or
            (Get-LocalGroupMember -SID $admin | Where-Object {$_.SID.Value -eq $account.SID.Value})) {
            throw 'DF137_EXPECTED_ORDINARY_SID'
        }
        $allSids+=$account.SID.Value
        $record.Profile=Join-Path (Join-Path ($anchor+'\') 'Users') $name
        if ((Test-Path -LiteralPath $record.Profile) -or
            (Get-CimInstance -ClassName Win32_UserProfile -Filter "SID = '$($account.SID.Value)'" -OperationTimeoutSec 4)) {
            throw 'DF137_PREEXISTING_PROFILE'
        }
    }
    $phase='fixture_provision'
    if (Test-Path -LiteralPath $root) { throw 'DF137_FIXTURE_OCCUPIED' }
    $null=New-Item -Path $root -ItemType Directory
    $ownedRoot=$true
    $inherit=[Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
    $roleSids=@($roles.Values | ForEach-Object {$_.Account.SID})
    Set-DF137Dacl $root 'ReadAndExecute' $roleSids 'None'
    $inputs=Join-Path $root 'inputs'
    $null=New-Item -Path $inputs -ItemType Directory
    Set-DF137Dacl $inputs 'ReadAndExecute' $roleSids $inherit
    foreach ($entry in $roles.Values) {
        $entry.Local=Join-Path $root $entry.Role
        $null=New-Item -Path $entry.Local -ItemType Directory
        Set-DF137Dacl $entry.Local 'Modify' @($entry.Account.SID) $inherit
    }
    foreach ($leaf in @('df137_sealed_reader.py','local_observation_131.py')) {
        $source=Get-Item -LiteralPath (Join-Path $PSScriptRoot $leaf)
        if ($source.PSIsContainer -or ($source.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            $source.Length -lt 1 -or $source.Length -gt 32768) { throw 'DF137_SOURCE_BOUNDS' }
        [IO.File]::Copy($source.FullName,(Join-Path $inputs $leaf),$false)
    }
    $custody=Join-Path $root 'sealed'
    $null=New-Item -Path $custody -ItemType Directory
    $acl=[Security.AccessControl.DirectorySecurity]::new()
    $acl.SetOwner($runner.User)
    $acl.SetAccessRuleProtection($true,$false)
    function Add-SealAce($sid,$rights,$inheritance,$propagation='None') {
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,$rights,$inheritance,$propagation,'Allow'))
    }
    foreach ($sid in @($runner.User,$admin,$system)) { Add-SealAce $sid 'FullControl' $inherit }
    $custodianSid=$roles.server.Account.SID
    $readerSid=$roles.wrong.Account.SID
    Add-SealAce $custodianSid 'ReadAndExecute, WriteData' 'None'
    Add-SealAce $custodianSid 'FullControl' 'ObjectInherit' 'InheritOnly'
    Add-SealAce $readerSid 'ReadAndExecute' 'None'
    Add-SealAce $readerSid 'Read' 'ObjectInherit' 'InheritOnly'
    Set-Acl -LiteralPath $custody -AclObject $acl
    $sd=(Get-Acl -LiteralPath $custody)
    $section=[Security.AccessControl.AccessControlSections]'Owner, Access'
    if (!$sd.AreAccessRulesProtected -or
        $sd.GetSecurityDescriptorSddlForm($section) -cne $acl.GetSecurityDescriptorSddlForm($section) -or
        ((Get-Item -LiteralPath $custody).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'DF137_SEAL_ACL_BINDING'
    }
    $probe=Join-Path $inputs 'df137_sealed_reader.py'
    $phase='server_role'
    Use-DF137Role $roles.server $roles.candidate.Account.SID.Value
    $serverProcess=$roles.server.Process
    $serverId=$serverProcess.Id
    $own=Read-DF137Role $roles.server 'READY'
    if ($serverProcess.HasExited -or $own.pid -ne $serverId -or $own.exact_acl -ne $true -or $own.local_only -ne $true) {
        throw 'DF137_READY_BINDING'
    }
    $ready=$true
    $phase='wrong_role'
    Use-DF137Role $roles.wrong ([string]$serverId)
    $wrong=Read-DF137Role $roles.wrong 'WRONG_ACCESS_DENIED'
    Wait-DF137Role $roles.wrong
    if ($wrong.winerror -ne 5 -or $serverProcess.HasExited) { throw 'DF137_WRONG_LIVE_DENIAL' }
    $denied=$true
    $phase='candidate_role'
    Use-DF137Role $roles.candidate ([string]$serverId)
    $binding=Read-DF137Role $roles.candidate 'SERVER_BIND'
    if ($binding.native_pid -ne $serverId -or $serverProcess.HasExited -or $roles.candidate.Process.HasExited) {
        throw 'DF137_CONNECTED_LIFETIME'
    }
    $bound=$true
    $phase='one_synthetic_exchange'
    # Only the out-of-band lifetime control is present on broker-owned streams.
    # Preserve ambiguous outcomes after this edge; never repeat the command.
    $approved=$true
    $roles.candidate.Process.StandardInput.Write("PROCEED"+[char]10)
    $roles.candidate.Process.StandardInput.Flush()
    $roles.candidate.Process.StandardInput.Close()
    $sent=Read-DF137Role $roles.candidate 'CANDIDATE_FRAME_SENT'
    $seal=Read-DF137Role $roles.server 'FIRST_BYTE_AND_FRAME_OBSERVED'
    if ($sent.data_frames -ne 1 -or $sent.accepted_ack -ne $true -or $seal.data_frames -ne 1 -or
        $seal.ack_sent -ne $true -or $seal.peer_sid_verified -ne $true -or $seal.reverted -ne $true -or
        $seal.complete -ne $true -or $seal.observed_eof -ne $true -or
        $seal.declarative_digest -cne '630dcd2966c4336691125448bbb25b4ff412a49c732db2c8abc1b8581bd710dd') {
        throw 'DF137_SCOPED_EXCHANGE'
    }
    $firstBusiness=$true
    $framing=$true
    $eof=$true
    $receivedDigest=$seal.declarative_digest
    $phase='seal_completion'
    $published=Read-DF137Role $roles.server 'SEALED'
    if ($published.sealed -ne $true) { throw 'DF137_SEAL_UNCONFIRMED' }
    $rid=@($published.receipt_id) -join ','
    if ($rid -cnotmatch '^[0-9]{1,10}(,[0-9]{1,10}){2}$') { throw 'DF137_RECEIPT_NATIVE_ID' }
    $sealed=$true
    $phase='terminal'
    Wait-DF137Role $roles.candidate
    Wait-DF137Role $roles.server
    $custodianExited=$true
    $phase='wrong_occurrence'
    Use-DF137Role $roles.wrong $custodianSid.Value 'stale' $staleOccurrence $rid
    $stale=Read-DF137Role $roles.wrong 'WRONG_OCCURRENCE_REFUSED'
    Wait-DF137Role $roles.wrong
    if ($stale.payload_opened -cne $false) { throw 'DF137_WRONG_OCCURRENCE_PAYLOAD' }
    $staleRefused=$true
    $phase='post_exit_readback'
    Use-DF137Role $roles.wrong $custodianSid.Value 'reader' $occurrence $rid
    $reopened=Read-DF137Role $roles.wrong 'ORIGINAL_READBACK'
    Wait-DF137Role $roles.wrong
    if ($reopened.sha256 -cne $receivedDigest -or $reopened.count -ne 32 -or
        $reopened.exact_occurrence -cne $true -or $reopened.identity_and_stability -cne $true) { throw 'DF137_REOPEN_BINDING' }
    $readbackVerified=$true
    $phase='rights_matrix'
    foreach ($entry in @($roles.candidate,$roles.wrong)) {
        Use-DF137Role $entry 'none' 'deny'
        $verdict=Read-DF137Role $entry 'RIGHTS_ACCESS_DENIED'
        Wait-DF137Role $entry
        if ($verdict.files_each -ne 5 -or $verdict.parent -ne 5 -or $verdict.winerror -ne 5) {
            throw 'DF137_RIGHTS_MATRIX'
        }
    }
    $rightsVerified=$true
    $reason='PASS_BOUNDED_SEALED_THIRD_READER'
} catch {
    if ($reason -ceq 'NOT_RUN') {
        $m=$_.Exception.Message
        $reason=if ($m -cmatch '^DF137_[A-Z_]{1,60}$') {$m} else {'DF137_NATIVE_OR_PROVISION_HOLD'}
    }
} finally {
    $summary=@{status=$reason;phase=$phase;server_native_acl_and_local_only_ready=$ready;
               wrong_ordinary_denied_while_server_live=$denied;candidate_server_instance_bound=$bound;
               control_release_sent_or_uncertain=$approved;first_business_observed=$firstBusiness;
               complete_framing=$framing;eof_observed=$eof;custodian_exit_verified=$custodianExited;
               sealed_create_new_flushed=$sealed;post_exit_readback=$readbackVerified;
               wrong_occurrence_refused_before_payload_open=$staleRefused;native_rights_matrix=$rightsVerified;
               synthetic_sha256=$receivedDigest;formal_acceptance=$false}
    Write-Output ("DF137_PRIMARY "+(ConvertTo-Json -InputObject $summary -Compress))
    foreach ($entry in $roles.Values) {
        if ($entry.Process) {
            try {
                if (!$entry.Process.HasExited) {
                    $entry.Process.Kill($true)
                    if (!$entry.Process.WaitForExit(5000)) { throw 'DF137_ROLE_STOP' }
                }
            } catch { $clean=$false }
            $entry.Process.Dispose()
        }
        if ($entry.Account -and $entry.Profile) {
            try {
                $profileFilter="SID = '$($entry.Account.SID.Value)'"
                $found=@()
                for ($i=1;$i -le 5;$i++) {
                    $found=@(Get-CimInstance -ClassName Win32_UserProfile -Filter $profileFilter -OperationTimeoutSec 4)
                    if ($found.Count -ne 1 -or !$found[0].Loaded) { break }
                    Start-Sleep -Milliseconds 300
                }
                if ($found.Count -eq 0) {
                    if (Test-Path -LiteralPath $entry.Profile) { throw 'DF137_UNOWNED_PROFILE' }
                } else {
                    if ($found.Count -ne 1 -or $found[0].SID -ne $entry.Account.SID.Value -or $found[0].Loaded -or
                        $found[0].Special -or $found[0].LocalPath -ine $entry.Profile) { throw 'DF137_PROFILE_BINDING' }
                    $obj=Get-Item -LiteralPath $entry.Profile -Force
                    if (!$obj.PSIsContainer -or ($obj.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF137_PROFILE_PATH' }
                    Remove-CimInstance -InputObject $found[0] -OperationTimeoutSec 4
                    if ((Test-Path -LiteralPath $entry.Profile) -or
                        (Get-CimInstance -ClassName Win32_UserProfile -Filter $profileFilter -OperationTimeoutSec 4)) {
                        throw 'DF137_PROFILE_REMAINS'
                    }
                }
            } catch { $clean=$false }
        }
        if ($entry.Account) {
            try {
                Remove-LocalUser -SID $entry.Account.SID
                if (Get-LocalUser -SID $entry.Account.SID -ErrorAction SilentlyContinue) { throw 'DF137_ACCOUNT_REMAINS' }
            } catch { $clean=$false }
        }
        if ($entry.Secret) { $entry.Secret.Dispose() }
    }
    if ($ownedRoot) {
        try {
            $safe=Get-Item -LiteralPath $root -Force
            if ($safe.FullName -ine $root -or (Split-Path -Parent $safe.FullName) -ine ($anchor+'\') -or
                (Split-Path -Leaf $safe.FullName) -cnotmatch '^df137-[0-9a-f]{32}$' -or
                ($safe.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'DF137_CLEANUP_PATH' }
            Remove-Item -LiteralPath $safe.FullName -Recurse -Force
            if (Test-Path -LiteralPath $root) { throw 'DF137_FIXTURE_REMAINS' }
        } catch { $clean=$false }
    }
    $runner.Dispose()
    Write-Output ("DF137_CLEANUP "+$(if ($clean) {'PASS'} else {'HOLD'}))
}
if ($reason -cne 'PASS_BOUNDED_SEALED_THIRD_READER' -or !$clean) { exit 2 }
