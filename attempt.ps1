$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$phase = 'ENTRY'
$ok = $false
$owner = $null
$root = $null
$account = $null
$accountName = $null
$didProvision = $false
$cleanup = $true
$broker = $null
$secret = $null
$clientProcesses = [Collections.Generic.List[Diagnostics.Process]]::new()
function Need([bool] $value) { if (!$value) { throw 'HOLD' } }
function Start-Native([string] $exe, [string[]] $arguments, [bool] $ordinary) {
    $info = [Diagnostics.ProcessStartInfo]::new()
    $info.FileName = (Join-Path $root $exe)
    $info.WorkingDirectory = $root
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.Environment.Clear()
    foreach ($key in @('SystemRoot','WINDIR','SystemDrive')) {
        $info.Environment[$key] = [Environment]::GetEnvironmentVariable($key)
    }
    $info.Environment['PATH'] = (Join-Path $env:SystemRoot 'System32')
    foreach ($arg in $arguments) { $info.ArgumentList.Add($arg) }
    if ($ordinary) {
        $info.Domain = $env:COMPUTERNAME
        $info.UserName = $accountName
        $info.Password = $secret
        $info.LoadUserProfile = $false
    }
    try {
        $p = [Diagnostics.Process]::Start($info)
        Need ($null -ne $p)
        return $p
    } finally {
        if ($ordinary) { $info.Password = $null }
    }
}
function Case([string] $brokerSid, [string] $mode, [bool] $ordinary, [string] $expected) {
    Need (!$broker.HasExited)
    $p = Start-Native 'client.exe' @($endpoint,$brokerSid,$mode) $ordinary
    $clientProcesses.Add($p)
    $out = $p.StandardOutput.ReadToEndAsync()
    $err = $p.StandardError.ReadToEndAsync()
    Need ($p.WaitForExit(12000))
    Need ($out.Wait(2000) -and $err.Wait(2000))
    Need ($p.ExitCode -eq 0 -and $out.Result.TrimEnd() -ceq $expected -and $err.Result -ceq '')
    Need (!$broker.HasExited)
}
try {
    Need ($env:CI -ceq 'true' -and $env:GITHUB_ACTIONS -ceq 'true' -and
          $env:RUNNER_OS -ceq 'Windows' -and $env:RUNNER_ARCH -ceq 'X64' -and
          $env:GITHUB_REPOSITORY -ceq 'eleancorleone-png/DistillFlow' -and
          $env:GITHUB_REF -ceq 'refs/heads/experiment/windows-local-mutual-auth-001' -and
          $env:GITHUB_EVENT_NAME -ceq 'push' -and $env:GITHUB_RUN_ATTEMPT -ceq '1')
    $phase = 'BUILD'
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $owner = $identity.User
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    Need ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))
    $ownerAccount = Get-LocalUser -SID $owner -ErrorAction Stop
    Need ($ownerAccount.Enabled -and $ownerAccount.SID.Value -ceq $owner.Value)
    $base = Get-Item -LiteralPath $env:ProgramData
    Need ($base.PSIsContainer -and !($base.Attributes -band [IO.FileAttributes]::ReparsePoint))
    $root = Join-Path $base.FullName ('DFLocalWitness-' + [Guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($root) | Out-Null
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetOwner($owner)
    $acl.SetAccessRuleProtection($true,$false)
    $inherit = [Security.AccessControl.InheritanceFlags]'ContainerInherit,ObjectInherit'
    $propagate = [Security.AccessControl.PropagationFlags]::None
    $allow = [Security.AccessControl.AccessControlType]::Allow
    $system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
    foreach ($sid in @($owner,$system)) {
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl',$inherit,$propagate,$allow))
    }
    Set-Acl -LiteralPath $root -AclObject $acl
    foreach ($file in @('server.cpp','client.cpp','winprobe.idl','compile.cmd')) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination $root
    }
    $finder = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    $vs = @(& $finder -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath 2>$null)
    Need ($LASTEXITCODE -eq 0 -and $vs.Count -eq 1)
    $vc = Join-Path $vs[0] 'Common7\Tools\VsDevCmd.bat'
    Need (Test-Path -LiteralPath $vc -PathType Leaf)
    $env:DF_VSDEV = $vc
    Push-Location $root
    try {
        & (Join-Path $env:SystemRoot 'System32\cmd.exe') /d /c compile.cmd *> $null
        Need ($LASTEXITCODE -eq 0)
    } finally {
        Pop-Location
        Remove-Item Env:\DF_VSDEV -ErrorAction SilentlyContinue
    }
    Need ((Test-Path -LiteralPath (Join-Path $root 'client.exe') -PathType Leaf) -and
          (Test-Path -LiteralPath (Join-Path $root 'server.exe') -PathType Leaf))
    $phase = 'FIXTURE'
    $accountName = 'dfma' + [Guid]::NewGuid().ToString('N').Substring(0,14)
    Need (@(Get-LocalUser | Where-Object Name -ceq $accountName).Count -eq 0)
    $secret = [Security.SecureString]::new()
    $random = [byte[]]::new(32)
    try {
        [Security.Cryptography.RandomNumberGenerator]::Fill($random)
        foreach ($ch in 'Aa7!'.ToCharArray()) { $secret.AppendChar($ch) }
        $alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
        foreach ($n in $random) { $secret.AppendChar($alphabet[$n % $alphabet.Length]) }
        $secret.MakeReadOnly()
        $didProvision = $true
        $account = New-LocalUser -Name $accountName -Password $secret -Description 'Disposable DF ncalrpc witness' -AccountExpires ((Get-Date).AddMinutes(20))
    } finally {
        [Array]::Clear($random,0,$random.Length)
    }
    $ordinarySid = $account.SID
    $users = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
    $admins = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
    if (!@(Get-LocalGroupMember -SID $users | Where-Object SID -eq $ordinarySid).Count) {
        Add-LocalGroupMember -SID $users -Member $account
    }
    Need ($ordinarySid.Value -match '^S-1-5-21(?:-\d+){4}$' -and
          $ordinarySid.Value -cne $owner.Value -and
          @(Get-LocalGroupMember -SID $users | Where-Object SID -eq $ordinarySid).Count -eq 1 -and
          @(Get-LocalGroupMember -SID $admins | Where-Object SID -eq $ordinarySid).Count -eq 0)
    $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($ordinarySid,'ReadAndExecute',$inherit,$propagate,$allow))
    Set-Acl -LiteralPath $root -AclObject $acl
    $verifyAcl = Get-Acl -LiteralPath $root
    Need ($verifyAcl.AreAccessRulesProtected -and $verifyAcl.GetOwner([Security.Principal.SecurityIdentifier]).Value -ceq $owner.Value)
    $endpoint = 'DFMA-' + [Guid]::NewGuid().ToString('N')
    $phase = 'BROKER'
    $broker = Start-Native 'server.exe' @($endpoint,$ordinarySid.Value,$owner.Value) $false
    $brokerErr = $broker.StandardError.ReadToEndAsync()
    $ready = $broker.StandardOutput.ReadLineAsync()
    Need ($ready.Wait(10000) -and $ready.Result -ceq 'BROKER_READY' -and !$broker.HasExited)
    $brokerOut = $broker.StandardOutput.ReadToEndAsync()
    $phase = 'EXPECTED_SERVER'
    Case $ordinarySid.Value 'server-denial' $true 'SERVER_DENIED'
    $phase = 'AUTHENTICATED_CALLER'
    Case $owner.Value 'caller-denial' $false 'CLIENT_DENIED'
    $phase = 'EMPTY_OPERATION'
    Case $owner.Value 'positive' $true 'CLIENT_OK'
    $phase = 'BROKER_EVENT_COUNTS'
    Need (!$broker.HasExited)
    $broker.Kill()
    Need ($broker.WaitForExit(5000) -and $brokerOut.Wait(5000) -and $brokerErr.Wait(5000))
    Need ($brokerErr.Result -ceq '' -and
          ($brokerOut.Result -replace '\r','').TrimEnd() -ceq "CALLER_DENIED`nCALLER_AUTHENTICATED`nEMPTY_DISPATCH")
    $ok = $true
} catch {
    $ok = $false
} finally {
    foreach ($proc in @($clientProcesses.ToArray()) + @($broker)) {
        if ($null -eq $proc) { continue }
        try {
            if (!$proc.HasExited) { $proc.Kill() }
            if (!$proc.WaitForExit(5000)) { $cleanup = $false }
            $proc.Dispose()
        } catch { $cleanup = $false }
    }
    if ($secret) { $secret.Dispose() }
    if ($didProvision) {
        try {
            $match = @(Get-LocalUser | Where-Object Name -ceq $accountName)
            if ($match.Count -gt 0) {
                Need ($null -ne $account -and $match.Count -eq 1 -and $match[0].SID.Value -ceq $account.SID.Value)
                Remove-LocalUser -SID $account.SID
            }
            Need (@(Get-LocalUser | Where-Object Name -ceq $accountName).Count -eq 0)
            if ($null -ne $account) {
                Need (@(Get-LocalUser | Where-Object SID -eq $account.SID).Count -eq 0)
                $profiles = @(Get-CimInstance -ClassName Win32_UserProfile | Where-Object SID -ceq $account.SID.Value)
                Need ($profiles.Count -eq 0)
            }
        } catch { $cleanup = $false }
    }
    if ($root) {
        try {
            $probe = Get-Item -LiteralPath $root
            Need ($probe.Name -match '^DFLocalWitness-[a-f0-9]{32}$' -and
                $probe.PSIsContainer -and !($probe.Attributes -band [IO.FileAttributes]::ReparsePoint))
            Remove-Item -LiteralPath $root -Recurse -Force
            Need (!(Test-Path -LiteralPath $root))
        } catch { $cleanup = $false }
    }
}
if (!$cleanup) { Write-Output 'HOLD CLEANUP'; exit 2 }
if (!$ok) { Write-Output "HOLD $phase"; exit 2 }
Write-Output 'PASS ACCOUNT_AUTH_ONLY wrong_server_denied=1 wrong_caller_denied=1 empty_dispatch=1 disposable_account_removed=1'
