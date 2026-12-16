#Requires -Version 5.1
[CmdletBinding()]
param([ValidateSet('Menu','InstallDev','CheckDev')][string]$Intent='Menu',[switch]$ElevatedStep)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
function Select-DevAction {
    param([string]$InputText)
    switch ($InputText.Trim()) {
        '1' { 'InstallDev' }
        '2' { 'CheckDev' }
        default { 'Cancel' }
    }
}
function Resolve-KitScript([string]$Name, [string]$Pin) {
    $path=Join-Path $PSScriptRoot $Name
    $item=Get-Item -LiteralPath $path -Force -ErrorAction Stop
    if ($item.PSIsContainer -or $item.Attributes -band [IO.FileAttributes]::ReparsePoint -or
        (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ine $Pin) {
        throw '套件文件校验不符。请重新解压完整压缩包，不要混用旧文件。'
    }
    return $item.FullName
}
if ($env:OS -ne 'Windows_NT' -or $PSVersionTable.PSEdition -ne 'Desktop' -or
    -not [Environment]::Is64BitProcess -or
    $ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
    throw 'Requires 64-bit Windows PowerShell 5.1 under existing host policy.'
}
if ($Host.Name -ne 'ConsoleHost' -or -not [Environment]::UserInteractive -or
    [Console]::IsInputRedirected -or [Console]::IsOutputRedirected -or
    $null -ne (Get-Variable -Name PSSenderInfo -ValueOnly -ErrorAction SilentlyContinue)) {
    throw '请用本机双击入口。不能在远程或重定向窗口运行。'
}
if ($ElevatedStep -and $Intent -ne 'InstallDev') { throw '确认范围不符，没有更改。' }
$principal=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
$isAdmin=$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Write-Host ''
Write-Host 'DistillFlow Dev 设置向导'
Write-Host '只处理 Dev 标准账号，不启动正式试验。'
if ($Intent -eq 'Menu') {
    Write-Host '1  第一次安装 Dev，并立即自检'
    Write-Host '2  Dev 已安装，只做自检'
    Write-Host '其他键或直接按 Enter：退出，不更改'
    $Intent=Select-DevAction (Read-Host '请选择')
}
if ($Intent -eq 'Cancel') { Write-Host '已退出，没有更改。'; return }

try {
    $setup=Resolve-KitScript 'Initialize-DistillFlowRole.ps1' '1a2ef6b423c7c9c95323ab7d47b59ce7bd3a1da59f40abc63086438d0d044634'
    $start=Resolve-KitScript 'Start-DistillFlowDevChecks.ps1' '12f12f1f72bc9027e48279e181882f16df01e29eb59dc9c7e7cd656a36706c39'
    if ($Intent -eq 'InstallDev' -and -not $isAdmin) {
        if ($ElevatedStep) { throw '未取得管理员确认，没有安装。' }
        $system=[Environment]::GetFolderPath('System')
        $exe=Join-Path $system 'WindowsPowerShell\v1.0\powershell.exe'
        if ($PSCommandPath.Contains('"') -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) {
            throw '无法核对本机 PowerShell 路径。'
        }
        Write-Host 'Windows 将弹出管理员确认；选择“否”不会安装。'
        $adminArgs = @('-NoLogo','-NoProfile','-File',('"' + $PSCommandPath + '"'),
                       '-Intent','InstallDev','-ElevatedStep')
        try {
            $elevated = Start-Process -FilePath $exe -Verb RunAs -ArgumentList $adminArgs -PassThru -Wait -ErrorAction Stop
        } catch {
            Write-Host '管理员确认未完成；没有启动安装。'
            return
        }
        if ($null -eq $elevated.ExitCode -or $elevated.ExitCode -ne 0) {
            Write-Host '设置未完成；请参照管理员窗口中的提示，不要重跑。'
        }
        return
    }
    if ($Intent -eq 'InstallDev') {
        $rows=@(& $setup -Mode Install -Lane Dev -VerifyDevAfterInstall)
        if ($rows -contains 'CANCELLED_NO_CHANGES') { Write-Host '已取消，没有创建账号。'; return }
        # Ignore the separately emitted review plan, but require exactly one layout and one check.
        $results=@($rows | ForEach-Object { $_ | ConvertFrom-Json } | Where-Object { $_.status -ne 'PLAN_ONLY' })
        if ($results.Count -ne 2) { throw '结果未确认。不要重跑，请把窗口状态发给 Dot。' }
        $layout=$results[0]
        $check=$results[1]
        if ($layout.lane -cne 'Dev' -or $layout.status -cne 'STATIC_LAYOUT_VERIFIED_NO_DISPATCH' -or
            $check.check -cne 'WorkspaceCheck' -or $check.status -cne 'DEV_CHECK_PASS') {
            throw '设置或自检结果未确认。不要重跑。'
        }
        Write-Host '设置完成并通过 Dev 自检。把这一行发给 Dot：'
        'DEV_SETUP_AND_CHECK_PASS'
    } else {
        if ($isAdmin) {
            [void](& $setup -Mode Inspect -Lane Dev)
            $row=(& $start -OwnerWorkspaceCheck) | ConvertFrom-Json
        } else {
            $row=(& $start) | ConvertFrom-Json
        }
        if ($row.check -cne 'WorkspaceCheck' -or $row.status -cne 'DEV_CHECK_PASS') { throw '自检结果未确认。' }
        Write-Host '自检通过。把这一行发给 Dot：'
        'DEV_CHECK_PASS'
    }
} catch {
    Write-Host ('没有完成：' + $_.Exception.Message)
    Write-Host '不要重新建号，不要发密码。把提示文字发给 Dot。'
    if ($ElevatedStep) { [void](Read-Host '按 Enter 关闭管理员窗口'); exit 1 }
    exit 1
}
if ($ElevatedStep) { [void](Read-Host '按 Enter 关闭管理员窗口') }
