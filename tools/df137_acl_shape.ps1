$ErrorActionPreference='Stop'
if (!$IsWindows -or $env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_RUN_ATTEMPT -cne '1' -or
    $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne 'refs/heads/work/w11-sealed-third-reader-137-fixture-recheck') { throw 'DF137_HOST_GUARD' }
$repo=(Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
if ((& git -C $repo rev-parse HEAD) -cne $env:GITHUB_SHA -or $LASTEXITCODE -ne 0) { throw 'DF137_PINNED_HEAD' }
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

function Inspect-DF137Dacl($Expected,$Actual,$FixturePath) {
    $section=[Security.AccessControl.AccessControlSections]'Owner, Access'
    $wanted=[Security.AccessControl.RawSecurityDescriptor]::new($Expected.GetSecurityDescriptorBinaryForm(),0)
    $observed=[Security.AccessControl.RawSecurityDescriptor]::new($Actual.GetSecurityDescriptorBinaryForm(),0)
    $w=$wanted.DiscretionaryAcl
    $o=$observed.DiscretionaryAcl
    $isPresent=[bool]($observed.ControlFlags -band [Security.AccessControl.ControlFlags]::DiscretionaryAclPresent)
    $isNonNullAndNonEmpty=($null -ne $o -and $o.Count -gt 0)
    $wantList=[Collections.Generic.List[string]]::new()
    $actualList=[Collections.Generic.List[string]]::new()
    $allSupported=$true
    foreach ($test in @(@{acl=$w;target=$wantList},@{acl=$o;target=$actualList})) {
        if ($null -eq $test.acl -or $test.acl.Count -lt 1 -or $test.acl.Count -gt 32) {
            $allSupported=$false
            continue
        }
        foreach ($ace in $test.acl) {
            # Raw binary equality covers ACE header flags (including propagation), mask and complete SID.
            if ($ace -isnot [Security.AccessControl.CommonAce] -or
                $ace.AceType -ne [Security.AccessControl.AceType]::AccessAllowed -or
                $ace.IsCallback -or $ace.OpaqueLength -ne 0 -or
                ($ace.AceFlags -band [Security.AccessControl.AceFlags]::Inherited) -or
                ($ace.AccessMask -band 0xF0000000) -ne 0 -or !$ace.SecurityIdentifier) {
                $allSupported=$false
                continue
            }
            $binary=[byte[]]::new($ace.BinaryLength)
            $ace.GetBinaryForm($binary,0)
            $test.target.Add([Convert]::ToBase64String($binary))
        }
    }
    $wantList.Sort([StringComparer]::Ordinal)
    $actualList.Sort([StringComparer]::Ordinal)
    $equal=$allSupported -and $wantList.Count -eq $actualList.Count
    if ($equal) {
        for ($i=0;$i -lt $wantList.Count;$i++) {
            if ($wantList[$i] -cne $actualList[$i]) { $equal=$false; break }
        }
    }
    $item=Get-Item -LiteralPath $FixturePath -Force
    $flags=$observed.ControlFlags
    $wantFlags=$wanted.ControlFlags
    return [ordered]@{
        owner_match=($null -ne $observed.Owner -and $observed.Owner.Equals($runner.User) -and $observed.Owner.Equals($wanted.Owner))
        dacl_present=$isPresent
        dacl_nonnull_nonempty=$isNonNullAndNonEmpty
        dacl_protected=$Actual.AreAccessRulesProtected
        dacl_canonical=$Actual.AreAccessRulesCanonical
        plain_explicit_allow_aces_only=$allSupported
        raw_ace_counted_multiset_match=$equal
        literal_sddl_match=($Actual.GetSecurityDescriptorSddlForm($section) -ceq $Expected.GetSecurityDescriptorSddlForm($section))
        desired_ai=[bool]($wantFlags -band [Security.AccessControl.ControlFlags]::DiscretionaryAclAutoInherited)
        actual_ai=[bool]($flags -band [Security.AccessControl.ControlFlags]::DiscretionaryAclAutoInherited)
        desired_ar=[bool]($wantFlags -band [Security.AccessControl.ControlFlags]::DiscretionaryAclAutoInheritRequired)
        actual_ar=[bool]($flags -band [Security.AccessControl.ControlFlags]::DiscretionaryAclAutoInheritRequired)
        fixed_directory_path=($item.PSIsContainer -and $item.FullName -ieq $FixturePath -and
                              (Split-Path -Parent $item.FullName) -ieq $root -and
                              (Split-Path -Leaf $item.FullName) -ceq 'sealed')
        no_reparse=(-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint))
    }
}

try {
    $description='DF137 disabled ACL fixture'
    if ($description.Length -gt 48 -or $description -cnotmatch '^[A-Z0-9a-z ]{1,48}$') { throw 'DF137_LOCAL_DESCRIPTION_SCOPE' }
    $allSids=@()
    foreach ($role in @('server','candidate','wrong')) {
        $name='d137'+$role.Substring(0,1)+$guid.Substring(0,12)
        $account=$null
        $record=[pscustomobject]@{Role=$role;Name=$name;Secret=$null;Account=$null;Process=$null;Errors=$null;Local=$null;Profile=$null}
        $roles[$role]=$record
        if (Get-LocalUser -Name $name -ErrorAction SilentlyContinue) { throw 'DF137_ACCOUNT_OCCUPIED' }
        $account=New-LocalUser -Name $name -NoPassword -Disabled -Description $description -AccountExpires (Get-Date).AddHours(1)
        $record.Account=$account
        if (!(Get-LocalGroupMember -SID $users | Where-Object {$_.SID.Value -eq $account.SID.Value})) {
            Add-LocalGroupMember -SID $users -Member $account
        }
        if ($account.Enabled -or $account.SID.Value -cnotmatch '^S-1-5-21(?:-\d+){4}$' -or $account.SID.Value -in $allSids -or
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
    $b=Inspect-DF137Dacl $acl $sd $custody
    Write-Output ('DF137_ACL_SHAPE '+(ConvertTo-Json -InputObject $b -Compress))
    if ($b.owner_match -and $b.dacl_present -and $b.dacl_nonnull_nonempty -and
        $b.dacl_protected -and $b.dacl_canonical -and $b.plain_explicit_allow_aces_only -and
        $b.raw_ace_counted_multiset_match -and $b.fixed_directory_path -and $b.no_reparse) {
        $reason=if ($b.literal_sddl_match) {'FIXTURE_IDENTICAL'} else {'FIXTURE_SEMANTIC_MATCH_LITERAL_DIFFERS'}
    } else { $reason='DF137_ACL_SEMANTIC_HOLD' }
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
               wrong_occurrence_refused_before_payload_open=$staleRefused;native_rights_matrix=$rightsVerified;role_process_start_count=0;
               synthetic_sha256=$receivedDigest;formal_acceptance=$false}
    Write-Output ("DF137_PRIMARY "+(ConvertTo-Json -InputObject $summary -Compress))
    foreach ($entry in $roles.Values) {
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
if ($reason -cnotin @('FIXTURE_IDENTICAL','FIXTURE_SEMANTIC_MATCH_LITERAL_DIFFERS') -or !$clean) { exit 2 }
