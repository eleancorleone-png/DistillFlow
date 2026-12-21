# Synthetic disposable slot only. No activation, account, editor or product invocation.
$ErrorActionPreference='Stop'
if ($env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_RUN_ATTEMPT -cne '1' -or
    $env:GITHUB_REPOSITORY -cne 'eleancorleone-png/DistillFlow' -or
    $env:GITHUB_REF -cne 'refs/heads/work/v1-cp314-managed-slot-preflight-once' -or
    $env:GITHUB_EVENT_NAME -cne 'push' -or !$IsWindows) {exit 1}
$phase='CREATE'
$owned=$false
$ok=$false
$clean=$false
$gate=Join-Path $PSScriptRoot 'managed_slot.ps1'
$leaf='df-slot-'+[guid]::NewGuid().ToString('N')
$root=Join-Path $env:RUNNER_TEMP $leaf
function Refusal([scriptblock]$action) {
    try { & $action } catch {
        if ($_.Exception.Message -ceq 'DF_SLOT_REFUSED') {return}
        throw
    }
    throw 'unexpected admission'
}
function Set-FixtureOwner([string]$path) {
    $a=Get-Acl -LiteralPath $path
    $a.SetOwner($admin)
    Set-Acl -LiteralPath $path -AclObject $a
}
function Check-Entry {
    # The gate must fail closed. Keep its expected 73 local to this child.
    $start=[Diagnostics.ProcessStartInfo]::new()
    $start.FileName=Join-Path $PSHOME 'pwsh.exe'
    $start.UseShellExecute=$false
    $start.RedirectStandardOutput=$true
    $start.RedirectStandardError=$true
    foreach ($arg in @('-NoProfile','-NonInteractive','-File',$gate,'-Slot',$root)) {
        $start.ArgumentList.Add($arg)
    }
    $proc=[Diagnostics.Process]::Start($start)
    try {
        $stdout=$proc.StandardOutput.ReadToEndAsync()
        $stderr=$proc.StandardError.ReadToEndAsync()
        if (!$proc.WaitForExit(30000)) { $proc.Kill($true); throw 'gate timeout' }
        Require-Slot ($stdout.Wait(5000) -and $stderr.Wait(5000) -and
            $proc.ExitCode -eq 73 -and $stderr.Result.Length -eq 0 -and
            $stdout.Result -cmatch '\ADF_SLOT_INCOMPLETE_OR_UNTRUSTED\r?\n\z')
    } finally { $proc.Dispose() }
}
try {
    . $gate -Slot $root
    $admin=[Security.Principal.SecurityIdentifier]::new([Security.Principal.WellKnownSidType]::BuiltinAdministratorsSid,$null)
    $a=[Security.AccessControl.DirectorySecurity]::new()
    $a.SetSecurityDescriptorSddlForm('O:BAD:P(A;OICI;FA;;;BA)(A;OICI;FA;;;SY)(A;OICI;0x1200a9;;;BU)')
    Require-Slot (!(Test-Path -LiteralPath $root))
    [IO.FileSystemAclExtensions]::Create([IO.DirectoryInfo]::new($root),$a)
    $owned=$true
    Assert-Node $root $true $true
    $phase='FIRST_BYTES'
    $zip=Join-Path $root 'python314.zip'
    $uri='https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip'
    $client=[Net.Http.HttpClient]::new()
    try {$bytes=$client.GetByteArrayAsync($uri).GetAwaiter().GetResult()} finally {$client.Dispose()}
    Require-Slot ($bytes.Length -eq 12663205 -and [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)) -ieq '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964')
    [IO.File]::WriteAllBytes($zip,$bytes)
    $phase='SDK'
    $sdk=Join-Path $root 'sdk314.zip'
    $builder=Join-Path $PSScriptRoot 'sdk_fetch_builder.py'
    $null=Read-Fixed $builder 2815 '7108f007bde026347f721285b3179a484f5255fcb0338be4fe5cbf0d21ca51f4'
    & (Join-Path $env:pythonLocation 'python.exe') -I -B -S $builder $sdk (Join-Path $PSScriptRoot 'windows-cp314-wheels.lock') (Join-Path $PSScriptRoot 'sdk-runtime.inventory.json') *> $null
    Require-Slot ($LASTEXITCODE -eq 0)
    $sdkHash='4f406c5357a9e1ceba626a5d45fe03f574feca555c0cb1833693d30e945f4329'
    $null=Read-Fixed $sdk 42614059 $sdkHash
    $phase='STAGE'
    foreach ($name in 'python314','sdk314') {
        [IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $root ($name+'.zip')),(Join-Path $root $name))
    }
    foreach ($item in Get-ChildItem -LiteralPath $root -Force -Recurse) { Set-FixtureOwner $item.FullName }
    $phase='RUNTIME'
    Assert-Runtime $root
    Write-Output 'DF_SLOT_RUNTIME_37_OK'
    $phase='SDK_TREE'
    Assert-Payload $root 'sdk314' 42614059 $sdkHash 1177
    Write-Output 'DF_SLOT_SDK_1177_OK'
    $phase='ENTRY_MISSING_COMPANION'
    Check-Entry
    Write-Output 'DF_SLOT_MISSING_COMPANION_HOLD_73'
    $phase='NEGATIVES'
    $exe=Join-Path $root 'python314\python.exe'
    $data=[IO.File]::ReadAllBytes($exe)
    $data[0]=$data[0] -bxor 1
    [IO.File]::WriteAllBytes($exe,$data)
    Refusal {Assert-Runtime $root}
    $data[0]=$data[0] -bxor 1
    [IO.File]::WriteAllBytes($exe,$data)
    Assert-Runtime $root
    $file=Join-Path $root 'python314\unexpected.pth'
    [IO.File]::WriteAllBytes($file,[byte[]]::new(0))
    Refusal {Assert-Runtime $root}
    [IO.File]::Delete($file)
    $bad=Get-Acl -LiteralPath $exe
    $bad.SetAccessRuleProtection($true,$true)
    Set-Acl -LiteralPath $exe -AclObject $bad
    Refusal {Assert-Runtime $root}
    Write-Output 'DF_SLOT_CHANGED_EXTRA_AND_ACL_REFUSED'
    $phase='ENTRY'
    Check-Entry
    Write-Output 'DF_SLOT_DIRECT_HOLD_73'
    $ok=$true
} catch { Write-Output ('DF_SLOT_HOLD_'+$phase) }
finally {
    if ($owned) {
        try {
            $top=Get-Item -LiteralPath $root -Force
            Require-Slot ($top.Parent.FullName -ceq $env:RUNNER_TEMP -and $top.Name -ceq $leaf -and $top.PSIsContainer)
            Assert-Node $root $true $true
            foreach ($item in Get-ChildItem -LiteralPath $root -Force -Recurse) {
                Require-Slot (!($item.Attributes -band [IO.FileAttributes]::ReparsePoint))
            }
            [IO.Directory]::Delete($root,$true)
            $clean=!(Test-Path -LiteralPath $root)
        } catch {$clean=$false}
    }
}
if (!$clean) {Write-Output 'DF_SLOT_CLEANUP_HOLD'; exit 1}
Write-Output 'DF_SLOT_CLEANUP_OK'
if (!$ok) {exit 1}
Write-Output 'DF_SLOT_OFFLINE_PREFLIGHT_ONLY_OK'
