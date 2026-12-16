#requires -Version 7.2
[CmdletBinding()]
param([Parameter(Mandatory)][string]$PythonExe, [Parameter(Mandatory)][string]$StockDir)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest

# Trusted, explicitly enabled, disposable hosted runner only.
if (!$IsWindows -or ![Environment]::Is64BitProcess -or
    $env:DISTILLFLOW_R58_NATIVE_TEST -cne '1' -or $env:GITHUB_ACTIONS -cne 'true' -or
    $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:GITHUB_REPOSITORY -ine 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or $env:GITHUB_REF -cnotmatch '^refs/heads/work/') {
    throw 'HOLD: explicitly enabled disposable GitHub-hosted Windows required.'
}
$owner=[Security.Principal.WindowsIdentity]::GetCurrent()
$system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$admin=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$users=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
if (!([Security.Principal.WindowsPrincipal]::new($owner)).IsInRole($admin)) {
    $owner.Dispose()
    throw 'HOLD: temporary account and literal-root provisioning unavailable.'
}

$nonce=[guid]::NewGuid().ToString('N')
$root=Join-Path ($env:SystemDrive+'\') ('df58-'+$nonce)
$inputs=Join-Path $root 'input'
$scratch=Join-Path $root 'scratch'
$pf=[Environment]::GetFolderPath([Environment+SpecialFolder]::ProgramFiles)
$qroot=Join-Path $pf 'DistillFlow-Q01'
$rroot=Join-Path $pf 'DistillFlow-R51'
$auth=Join-Path $qroot 'Authority'
$cust=Join-Path $qroot 'Custody'
$files=[Collections.Generic.List[string]]::new()
$dirs=[Collections.Generic.List[string]]::new()
$probes=[Collections.Generic.List[object]]::new()
$cleanup=[Collections.Generic.List[string]]::new()
$ascii=[Text.Encoding]::ASCII
$utf8=[Text.UTF8Encoding]::new($false)
$stock=[ordered]@{
    q01=@{filename='DistillFlow-Q01-Review.exe';sha256='28c00e5ef9b4d602d7fb8eecf01cfec750801df2c41f339e9b006391ac8e2cc8'}
    r51=@{filename='DistillFlow-R51-Review.exe';sha256='c339dce2d7f70fe73d22b15384fd9bf40c1ee62ea730c97b3642f5bc2a9e1001'}
}
$account=$null; $worker=$null; $started=$false; $phase='init'; $problem=$null
$report=$null; $workerCode=$null; $before=$null; $after=$null; $unchanged=$false
$absentBefore=$false; $absentAfter=$false; $planPin=$null; $manifests=$null; $caseList=$null
$secret=[Security.SecureString]::new()
$rng=[Security.Cryptography.RandomNumberGenerator]::Create()
$entropy=[byte[]]::new(40)

function Plain([string]$Path,[bool]$Directory) {
    if (![IO.Path]::IsPathFullyQualified($Path) -or $Path -notmatch '^[A-Za-z]:\\') {
        throw 'Local absolute fixture path required.'
    }
    $item=Get-Item -LiteralPath $Path -Force
    if ($item.PSIsContainer -ne $Directory -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Plain fixture path required.'
    }
    $parent=[IO.DirectoryInfo]::new([IO.Path]::GetDirectoryName($item.FullName))
    while ($null -ne $parent -and $null -ne $parent.Parent) {
        if (!$parent.Exists -or ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Missing or reparse fixture parent.'
        }
        $parent=$parent.Parent
    }
}

function R51-RootAbsent {
    # Metadata lookup of the literal root only; never enumerate it or read a historical file.
    try { $null=Get-Item -LiteralPath $rroot -Force -ErrorAction Stop; return $false }
    catch [System.Management.Automation.ItemNotFoundException] { return $true }
}

function Protect([string]$Path,[bool]$Directory,[Security.AccessControl.FileSystemRights]$Rights,
                 [bool]$Inherit=$false) {
    $acl=if ($Directory) {[Security.AccessControl.DirectorySecurity]::new()}
         else {[Security.AccessControl.FileSecurity]::new()}
    $flags=[Security.AccessControl.InheritanceFlags]::None
    if ($Inherit) { $flags=[Security.AccessControl.InheritanceFlags]::ContainerInherit -bor
                            [Security.AccessControl.InheritanceFlags]::ObjectInherit }
    $acl.SetOwner($owner.User)
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($principal in @($system,$admin,$owner.User)) {
        $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($principal,'FullControl',$flags,'None','Allow'))
    }
    $acl.SetAccessRule([Security.AccessControl.FileSystemAccessRule]::new($account.SID,$Rights,$flags,'None','Allow'))
    Set-Acl -LiteralPath $Path -AclObject $acl
}

function Make-Dir([string]$Path,[string]$Id,[switch]$Writable) {
    $null=New-Item -Path $Path -ItemType Directory -ErrorAction Stop
    $dirs.Add($Path)
    if ($Writable) { Protect $Path $true 'Modify' $true }
    else {
        Protect $Path $true 'ReadAttributes, Traverse, Synchronize'
        $probes.Add([ordered]@{ id=$Id;path=$Path;directory=$true })
    }
}

function Make-File([string]$Path,[byte[]]$Body,[string]$Id,[switch]$Executable) {
    $stream=[IO.File]::Open($Path,'CreateNew','Write','None')
    $files.Add($Path)
    try { $stream.Write($Body,0,$Body.Length); $stream.Flush($true) }
    finally { $stream.Dispose() }
    $rights=if ($Executable) {'ReadAndExecute'} else {'Read'}
    Protect $Path $false $rights
    $probes.Add([ordered]@{ id=$Id;path=$Path;directory=$false })
}

function Hash-Process([string[]]$Paths) {
    # Separate process from the fixture producer, before the standard worker
    # starts. This is not a claim of independently administered custody.
    $code=@'
import hashlib, json, os, stat, sys
out = {}
for p in sys.argv[1:]:
    i = os.lstat(p)
    if (not stat.S_ISREG(i.st_mode) or i.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not 0 < i.st_size <= (2 << 20)):
        raise SystemExit(3)
    with open(p, "rb") as f:
        b = f.read((2 << 20) + 1)
    if len(b) != i.st_size:
        raise SystemExit(4)
    out[p] = dict(sha256=hashlib.sha256(b).hexdigest(), bytes=len(b),
                  file_id=str(i.st_ino), volume=str(i.st_dev))
print(json.dumps(out, ensure_ascii=True, sort_keys=True))
'@
    $json=& $PythonExe -I -B -S -c $code @Paths
    if ($LASTEXITCODE -ne 0) { throw 'Manifest/fixture hash process failed.' }
    $rows=$json | ConvertFrom-Json -AsHashtable
    if ($rows.Count -ne $Paths.Count) { throw 'Incomplete fixture pin coverage.' }
    return $rows
}

function Expected([byte[]]$Body) {
    return [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($Body)).ToLowerInvariant()
}

function Snapshot {
    $hashes=Hash-Process -Paths ($files.ToArray())
    $dacl=[ordered]@{}
    $scope=[Security.AccessControl.AccessControlSections]::Owner -bor
           [Security.AccessControl.AccessControlSections]::Group -bor
           [Security.AccessControl.AccessControlSections]::Access
    foreach ($path in @($pf)+@($probes | ForEach-Object { $_.path })) {
        $acl=Get-Acl -LiteralPath $path
        $dacl[$path]=[ordered]@{ protected=$acl.AreAccessRulesProtected;
                               sddl=$acl.GetSecurityDescriptorSddlForm($scope) }
        if ($path -ne $pf -and !$acl.AreAccessRulesProtected) { throw 'Unprotected fixture DACL.' }
    }
    return [ordered]@{ files=$hashes;acl=$dacl }
}

function Flip([string]$Pin) {
    $c=if ($Pin[0] -eq '0') {'1'} else {'0'}
    return $c+$Pin.Substring(1)
}

function Manifest([string]$Id,[string]$Profile,[string]$Reviewer,[string]$First,[string]$P1,
                  [string]$Second,[string]$P2) {
    $text=@($Profile,$Reviewer,'r58-cloud-synthetic-004','fixed-attempt-004',$First,$P1,$Second,$P2) -join [char]10
    $b=$ascii.GetBytes($text+[char]10)
    $p=Join-Path $inputs ($Id+'.txt')
    Make-File $p $b $Id
    return @{ path=$p;expected=(Expected $b) }
}

function Case([string]$Id,[string]$Profile,[string]$Path,[string]$Pin,[bool]$Positive=$false) {
    $s=if ($Positive) {'FILES_MATCHED_REVIEW_ONLY'} else {'HOLD_NO_QUALIFICATION'}
    $e=if ($Positive) {0} else {2}
    return [ordered]@{ id=$Id;profile=$Profile;path_for_input=$Path;pin=$Pin;expected_status=$s;expected_exit=$e }
}

try {
    $phase='fixed-inputs-and-absent-r51-root'
    Plain $pf $true
    Plain $StockDir $true
    Plain $PythonExe $false
    if ([IO.Path]::GetFileName($PythonExe) -ine 'python.exe' -or $env:GITHUB_SHA -cnotmatch '^[0-9a-f]{40}$' -or
        $env:GITHUB_RUN_ID -notmatch '^\d+$' -or $env:GITHUB_RUN_ATTEMPT -notmatch '^\d+$') { throw 'Unexpected CI inputs.' }
    $absentBefore=R51-RootAbsent
    if (!$absentBefore -or (Test-Path -LiteralPath $qroot) -or (Test-Path -LiteralPath $root)) {
        throw 'A fixture root already exists or R51 root absence is unproven.'
    }

    $phase='temporary-account'
    $rng.GetBytes($entropy)
    $alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    foreach ($ch in 'Aa7!'.ToCharArray()) { $secret.AppendChar($ch) }
    foreach ($x in $entropy) { $secret.AppendChar($alphabet[$x % $alphabet.Length]) }
    [Array]::Clear($entropy,0,$entropy.Length)
    $secret.MakeReadOnly()
    $name='df58-'+$nonce.Substring(0,14)
    $account=New-LocalUser -Name $name -Password $secret -Description 'Temporary R58 synthetic reviewer' -AccountExpires ((Get-Date).AddHours(1))
    if (!(Get-LocalGroupMember -SID $users | Where-Object { $_.SID.Value -eq $account.SID.Value })) {
        Add-LocalGroupMember -SID $users -Member $account
    }

    $phase='sealed-fixtures'
    Make-Dir $root 'private-root'
    Make-Dir $inputs 'readonly-inputs'
    Make-Dir $scratch 'scratch' -Writable
    Make-Dir $qroot 'q01-root'
    Make-Dir $auth 'authority-root'
    Make-Dir $cust 'custody-root'
    foreach ($record in $stock.Values) {
        $path=Join-Path $StockDir $record.filename
        Plain $path $false
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $record.sha256) {
            throw 'Archived PE SHA changed.'
        }
        Make-File (Join-Path $inputs $record.filename) ([IO.File]::ReadAllBytes($path)) $record.filename -Executable
    }
    foreach ($scriptName in @('r58_stock_console.py','test_r58_ordinary.py')) {
        $path=Join-Path $PSScriptRoot $scriptName
        Plain $path $false
        Make-File (Join-Path $inputs $scriptName) ([IO.File]::ReadAllBytes($path)) $scriptName
    }
    $n1='synthetic-r58-authority.json'; $n2='synthetic-r58-custody.json'
    $a=Join-Path $auth $n1; $b=Join-Path $cust $n2
    $b1=$ascii.GetBytes('{"fixture":"DF-R58-CLOUD-004/1","role":"authority","synthetic":true}'+[char]10)
    $b2=$ascii.GetBytes('{"fixture":"DF-R58-CLOUD-004/1","role":"custody","synthetic":true}'+[char]10)
    Make-File $a $b1 'authority-evidence'
    Make-File $b $b2 'custody-evidence'
    $evidence=Hash-Process -Paths @($a,$b)
    $p1=$evidence[$a]['sha256']; $p2=$evidence[$b]['sha256']
    if ($p1 -cne (Expected $b1) -or $p2 -cne (Expected $b2)) { throw 'Fixed evidence bytes mismatch.' }

    $phase='independent-case-pins'
    $q='DF-Q01-REVIEW/1'; $r='DF-R51-REVIEW/1'; $sid=$account.SID.Value
    $ok=Manifest 'q01-exact' $q $sid $n1 $p1 $n2 $p2
    $wrongSid=Manifest 'q01-wrong-sid' $q 'S-1-5-32-544' $n1 $p1 $n2 $p2
    $wrongEvidence=Manifest 'q01-wrong-evidence-sha' $q $sid $n1 (Flip $p1) $n2 $p2
    $wrongPath=Join-Path $inputs 'never-provisioned-manifest.txt'
    $off='R51-observer-offline-proof.json'; $listener='listener-00400000000000000000000000000000.json'
    $offPin='bd51e893b324c467b4f28029763fd6a571f51e0e3aa07f0c211429ebc939d7e6'
    $listenPin='c0c398c475b823c135eda0246e36eaf8ef61fdf77efb1db3df783697ac89c0d6'
    $archive=Manifest 'r51-archived-pins-missing-evidence' $r $sid $off $offPin $listener $listenPin
    $synthetic=Manifest 'r51-synthetic-pins' $r $sid $off $p1 $listener $p2
    $m=@($ok,$wrongSid,$wrongEvidence,$archive,$synthetic)
    $manifests=Hash-Process -Paths @($m | ForEach-Object { $_.path })
    foreach ($entry in $m) {
        if ($manifests[$entry.path]['sha256'] -cne $entry.expected) { throw 'Independent manifest digest mismatch.' }
    }
    $pin=$manifests[$ok.path]['sha256']
    $caseList=@(
        (Case 'q01-exact' 'q01' $ok.path $pin $true),
        (Case 'q01-wrong-sid' 'q01' $wrongSid.path $manifests[$wrongSid.path]['sha256']),
        (Case 'q01-wrong-external-sha' 'q01' $ok.path (Flip $pin)),
        (Case 'q01-wrong-evidence-sha' 'q01' $wrongEvidence.path $manifests[$wrongEvidence.path]['sha256']),
        (Case 'q01-wrong-path' 'q01' $wrongPath $pin),
        (Case 'r51-archived-pins-missing-evidence' 'r51' $archive.path $manifests[$archive.path]['sha256']),
        (Case 'r51-synthetic-pins' 'r51' $synthetic.path $manifests[$synthetic.path]['sha256'])
    )
    $config=Join-Path $inputs 'readonly-plan.json'
    $plan=[ordered]@{ profile='DF-R58-CLOUD-004/1';expected_sid=$sid;stock=$stock;cases=$caseList;
        evidence=@{ first_sha256=$p1;second_sha256=$p2 };
        access_probes=(@($probes.ToArray())+@([ordered]@{id='readonly-plan';path=$config;directory=$false})) }
    Make-File $config ($utf8.GetBytes(($plan | ConvertTo-Json -Depth 10 -Compress))) 'readonly-plan'
    $before=Snapshot
    $planPin=$before.files[$config]['sha256']
    foreach ($item in $stock.Values) {
        if ($before.files[(Join-Path $inputs $item.filename)]['sha256'] -cne $item.sha256) {
            throw 'Worker PE not matched to archived pins.'
        }
    }

    $phase='read-only-native-worker'
    $launch=[Diagnostics.ProcessStartInfo]::new()
    $launch.FileName=$PythonExe
    $launch.UseShellExecute=$false; $launch.LoadUserProfile=$false
    $launch.UserName=$account.Name; $launch.Domain=$env:COMPUTERNAME; $launch.Password=$secret
    $launch.WorkingDirectory=$scratch
    $launch.RedirectStandardOutput=$true; $launch.RedirectStandardError=$true; $launch.RedirectStandardInput=$true
    $launch.Environment.Clear()
    $launch.Environment['SystemRoot']=$env:SystemRoot
    $launch.Environment['WINDIR']=$env:SystemRoot
    $launch.Environment['SystemDrive']=$env:SystemDrive
    foreach ($var in @('TEMP','TMP','USERPROFILE','LOCALAPPDATA')) { $launch.Environment[$var]=$scratch }
    foreach ($arg in @('-I','-B','-S',(Join-Path $inputs 'test_r58_ordinary.py'),$sid,$config,$planPin,$scratch)) {
        $launch.ArgumentList.Add($arg)
    }
    $worker=[Diagnostics.Process]::new(); $worker.StartInfo=$launch; $started=$worker.Start()
    if (!$started) { throw 'Ordinary worker did not start.' }
    $worker.StandardInput.Close()
    $out=$worker.StandardOutput.ReadToEndAsync(); $err=$worker.StandardError.ReadToEndAsync()
    if (!$worker.WaitForExit(250000)) { throw 'Ordinary worker timed out.' }
    $workerCode=$worker.ExitCode
    if (!$out.Wait(10000) -or !$err.Wait(10000)) { throw 'Ordinary worker output did not close.' }
    $report=$out.GetAwaiter().GetResult() | ConvertFrom-Json -AsHashtable
    $null=$err.GetAwaiter().GetResult()
}
catch {
    $inner=$_.Exception.GetBaseException()
    $problem=[ordered]@{ phase=$phase;exception=$inner.GetType().Name }
    if ($inner -is [ComponentModel.Win32Exception]) { $problem.native_error=$inner.NativeErrorCode }
}
finally {
    if ($started) {
        try {
            if (!$worker.HasExited) {
                $worker.Kill($true)
                if (!$worker.WaitForExit(10000)) {throw 'Worker not stopped.'}
            }
        } catch {$cleanup.Add('ordinary-process')}
    }
    if ($null -ne $worker) {$worker.Dispose()}
    if ($null -ne $before) {
        try {
            $after=Snapshot
            $equal=($before | ConvertTo-Json -Depth 12 -Compress) -ceq ($after | ConvertTo-Json -Depth 12 -Compress)
            $absentAfter=R51-RootAbsent
            $unchanged=$equal -and $absentAfter
        } catch {$cleanup.Add('after-snapshot')}
    }
    if ($null -ne $account) {
        try {Remove-LocalUser -SID $account.SID -ErrorAction Stop}
        catch {$cleanup.Add('temporary-account')}
    }
    foreach ($path in $files) {
        try { Plain $path $false; [IO.File]::Delete($path) }
        catch {$cleanup.Add('created-file')}
    }
    for ($i=$dirs.Count-1;$i -ge 0;$i--) {
        try { Plain $dirs[$i] $true; [IO.Directory]::Delete($dirs[$i],$false) }
        catch {$cleanup.Add('created-directory')}
    }
    [Array]::Clear($entropy,0,$entropy.Length)
    $rng.Dispose(); $secret.Dispose(); $owner.Dispose()
}
$pass=$null -eq $problem -and $cleanup.Count -eq 0 -and $unchanged -and $workerCode -eq 0 -and
      $null -ne $report -and $report['status'] -ceq 'NATIVE_R58_ORDINARY_REVIEW_ONLY_PASS' -and
      $report['plan_sha256'] -ceq $planPin
$status=if ($pass) {'NATIVE_R58_READONLY_CLOUD_PASS'}
        elseif ($null -ne $report -and $report['status'] -ceq 'BLOCKED_CONSOLE_OR_POLICY') {'BLOCKED_CONSOLE_OR_POLICY'}
        else {'NATIVE_R58_READONLY_CLOUD_HOLD'}
[ordered]@{
    status=$status;commit=$env:GITHUB_SHA;run_id=$env:GITHUB_RUN_ID;run_attempt=$env:GITHUB_RUN_ATTEMPT
    stock=$stock;worker_exit_code=$workerCode;worker=$report;setup_problem=$problem
    plan_sha256=$planPin;manifest_digests=$manifests;case_inputs=$caseList
    r51_root_absent_before=$absentBefore;r51_root_absent_after=$absentAfter
    bytes_file_id_and_acl_unchanged=$unchanged;snapshot_before=$before;snapshot_after=$after
    cleanup_failures=$cleanup.ToArray();owner_machine_acceptance='not_run'
    formal_w07_acceptance=$false;production_independent_custody=$false
} | ConvertTo-Json -Depth 20 -Compress
if (!$pass) {exit 1}
