# DistillFlow 离线安装套件：到第一份双快照计划

此套件装的是固定产品 `31ac838cacb3a1d3cde8ea256638b0f2bfaa145a`（0.16.0）。普通账户已安装 Python 3.11 或更新版本即可读这个离线流程；无需管理员、root、Git、仓库、模型账户或连接网络。Windows 还可以演示首份公开合成计划；Linux 到安装检查为止，没有 Windows 原生 FILE 演示。本套件不是安装程序、正式发布或 V1 验收。

## 1. 先在套件之外取得三个固定摘要

用可信固定工程归档里的**独立副本**读本说明，在打开 ZIP 或运行任何随包代码之前取得下面三项。没有可信外部副本、缺项、不能把外钉对应到确切套件，或任一摘要不符：停止。不用 ZIP 中的说明或 `kit-manifest.json` 自证，不用重新计算后的摘要替代应核验值。

| 摘要 | 从哪里取得 |
|---|---|
| `OuterPin` | 同轮固定工程回执中的 019 外层 SHA-256（对照工具提交、内包提交和 Actions run）。先验这层，才查看或解开外层 ZIP。 |
| `InnerPin` | 018 正式工程回执的固定内包 SHA-256：`0acc774b09cd91b844831d462e654c6291c39eb47e70de82170bd5f019ce2ec4`。 |
| `InstallerPin` | 固定原装 `bundle_installer.py` 的外部 SHA-256：`68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3`；对应 Git blob `024e02d6a50a38060976c290c11bd53efddc83fe`。 |

外包只应有 `INSTALL.md`、`bundle_installer.py`、`distillflow-product.zip`、`kit-manifest.json`。外层 SHA-256 来自包外的可重复构建结果，不是签名。包内清单用于检查一致性，不能证明发布者或来源独立。

## 2. 双平台：先核验，再安装，再单独运行 `doctor`

预先填好 `Kit`（外 ZIP 的绝对路径）和上节三个外部摘要。`Staging` 和 `Workspace` 是由你独占的、不存在且互不包含的绝对目录；它们的父目录须已存在，不用链接或共享目录。不以覆盖旧安装解决失败。Windows 用 `$PythonExe` 指向已安装的 `python.exe` 绝对路径，在同一个普通用户 PowerShell 会话中执行：

```powershell
$ErrorActionPreference = 'Stop'
foreach ($Pin in @($OuterPin, $InnerPin, $InstallerPin)) {
  if ($Pin -cnotmatch '^[0-9a-f]{64}$') { throw 'Missing independently retained SHA-256 pin' }
}
if ((Get-FileHash -LiteralPath $Kit -Algorithm SHA256).Hash.ToLowerInvariant() -cne $OuterPin) { throw 'Wrong outer kit; do not open' }
if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Workspace)) { throw 'Use new private folders' }
Expand-Archive -LiteralPath $Kit -DestinationPath $Staging
$Installer = Join-Path $Staging 'bundle_installer.py'
$Product = Join-Path $Staging 'distillflow-product.zip'
if ((Get-FileHash -LiteralPath $Product -Algorithm SHA256).Hash.ToLowerInvariant() -cne $InnerPin) { throw 'Wrong inner archive; do not run' }
if ((Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash.ToLowerInvariant() -cne $InstallerPin) { throw 'Wrong installer; do not run' }
& $PythonExe -I -B -S -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 2)'
if ($LASTEXITCODE -ne 0) { throw 'Use existing Python 3.11 or newer' }
& $PythonExe -I -B -S $Installer verify $Product --sha256 $InnerPin
if ($LASTEXITCODE -ne 0) { throw 'Archive verify failed' }
New-Item -ItemType Directory -Path $Workspace | Out-Null
& $PythonExe -I -B -S $Installer init-workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Workspace initialization failed' }
$Installed = & $PythonExe -I -B -S $Installer install $Product --sha256 $InnerPin --workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Install failed' }
$Installed = $Installed | ConvertFrom-Json
if ($Installed.status -cne 'FILES_INSTALLED_NOT_EXECUTED' -or $Installed.sha256 -cne $InnerPin -or
    $Installed.workspace_relative_path -cne 'distillflow-personal-cloud@0.16.0') { throw 'Unexpected installation' }
$Bundle = Join-Path $Workspace $Installed.workspace_relative_path
$Launch = Join-Path $Bundle 'preview\launch.py'
$Doctor = & $PythonExe -I -B -S $Launch doctor
if ($LASTEXITCODE -ne 0) { throw 'Installed source check failed' }
$Doctor = $Doctor | ConvertFrom-Json
if ($Doctor.status -cne 'INSTALLED_SOURCE_CONSISTENT' -or $Doctor.scope -cne 'INSTALLED_SOURCE_RECORD_ONLY') { throw 'Unexpected doctor result' }
```

Linux 用同一普通账户，在受控 shell 中执行；使用系统的 `sha256sum`、`unzip` 与已安装的 `python3`：

```sh
case "$OuterPin$InnerPin$InstallerPin" in *[!0123456789abcdef]*) exit 2;; esac
[ "${#OuterPin}" -eq 64 ] && [ "${#InnerPin}" -eq 64 ] && [ "${#InstallerPin}" -eq 64 ] || exit 2
sha() { line=$(sha256sum < "$1") || return 2; printf '%s\n' "${line%% *}"; }
[ "$(sha "$Kit")" = "$OuterPin" ] || exit 2
[ ! -e "$Staging" ] && [ ! -L "$Staging" ] && [ ! -e "$Workspace" ] && [ ! -L "$Workspace" ] || exit 2
umask 077
unzip -q "$Kit" -d "$Staging" || exit 2
Installer=$Staging/bundle_installer.py; Product=$Staging/distillflow-product.zip
[ "$(sha "$Product")" = "$InnerPin" ] && [ "$(sha "$Installer")" = "$InstallerPin" ] || exit 2
python3 -I -B -S -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 2)' || exit 2
python3 -I -B -S "$Installer" verify "$Product" --sha256 "$InnerPin" || exit 2
mkdir -- "$Workspace" || exit 2
python3 -I -B -S "$Installer" init-workspace "$Workspace" || exit 2
python3 -I -B -S "$Installer" install "$Product" --sha256 "$InnerPin" --workspace "$Workspace" || exit 2
# 确认回执是 FILES_INSTALLED_NOT_EXECUTED，摘要正确且相对路径为下列固定标签。
Bundle=$Workspace/distillflow-personal-cloud@0.16.0
python3 -I -B -S "$Bundle/preview/launch.py" doctor || exit 2
```

Linux 应看到 `INSTALLED_SOURCE_CONSISTENT` / `INSTALLED_SOURCE_RECORD_ONLY`，然后停止。`doctor` 只核对已安装文件与包内来源记录，不认证启动器本身、签名、真实任务或正式资格。失败时保留现场；如需重装，用独立核验的套件和**新的**专用工作区，不移动或修改现有安装来让检查通过。

## 3. 仅 Windows：到第一份双快照计划就停止

新设 `$FixtureWorkspace`、`$TransactionRoot`（两个已存在、由普通用户独占、互不包含的绝对本地固定磁盘目录）、`$Work`（尚不存在的准备目录）、`$Out`（尚不存在的绝对 `.json` 路径，父目录已存在）。所有路径都在安装目录之外；不要用原项目。`$FixtureWorkspace` 必须是给这次演示的新空目录。代码块只写下述公开字节；依赖是预览中的固定注释，不是执行、测试或修改目标。

```powershell
$Source = Join-Path $FixtureWorkspace 'logic.py'
$Dependency = Join-Path $FixtureWorkspace 'half_context.py'
if ((Test-Path -LiteralPath $Source) -or (Test-Path -LiteralPath $Dependency)) { throw 'Use a new fixture folder' }
[IO.File]::WriteAllBytes($Source, [Text.Encoding]::ASCII.GetBytes("def half(n):`n    return n // 2`n"))
[IO.File]::WriteAllBytes($Dependency, [Text.Encoding]::ASCII.GetBytes("# Public half fixture context only.`n"))
$SourcePin = '247b1b9b6d41200b8d422d793f53d8b58650ffc82169ea7a0c31be11675d6730'
$DependencyPin = 'acd850809cc337e7c3654ea59f4fca85d2e4fc149faf903b28ff883c7385c309'
$FixturePin = '8c380f59e141443652bd7a040eece19332337bb23b449e8c6e3b72639bda0483'
$P = & $PythonExe -I -B -S $Launch prepare `
  --source $Source --sha256 $SourcePin --length 31 --approve-local-snapshot `
  --dependency $Dependency --dependency-sha256 $DependencyPin --dependency-length 36 --approve-local-dependency `
  --project public-half-fixture --symbol half --task 'Round odd values up.' --work $Work
if ($LASTEXITCODE -ne 0) { throw 'Prepare halted; preserve its audit directory' }
$P = $P | ConvertFrom-Json
if ($P.status -cne 'PREPARED') { throw 'No final reviewed catalog' }
$V = & $PythonExe -I -B -S $Launch preview --spec $P.spec --manifest-sha256 $P.manifest_sha256 --out $Out
if ($LASTEXITCODE -ne 0) { throw 'Preview halted' }
$V = $V | ConvertFrom-Json
if ($V.status -cne 'PREVIEW' -or (Get-FileHash -LiteralPath $Out -Algorithm SHA256).Hash.ToLowerInvariant() -cne $V.artifact_sha256) { throw 'Bad preview' }
# 保留准备返回的清单钉和预览返回的 artifact_sha256；不从被审阅文件重新取得钉。
$Plan = & $PythonExe -I -B -S $Launch fixture-plan --root $TransactionRoot --workspace $FixtureWorkspace `
  --transaction-id 'first-offline-plan' --spec $P.spec --manifest-sha256 $P.manifest_sha256 `
  --preview $Out --preview-sha256 $V.artifact_sha256 --fixture-sha256 $FixturePin
if ($LASTEXITCODE -ne 0) { throw 'Plan halted' }
$Plan = $Plan | ConvertFrom-Json
if ($Plan.status -cne 'FIXTURE_PLAN' -or $Plan.release -ne $false) { throw 'Unexpected plan' }
$Plan | Format-List status, release
$Plan.diff
```

计划只应显示 `logic.py` 中 `n // 2` 变为 `(n + 1) // 2`。两份源文件仍保持原样，`fixture-plan` 不创建事务副本；准备阶段会写入本地 FILE 审计。没有最终规格时不继续；错误预览或摘要不能自行重算绕过。**到这里停止。** 计划中的 apply/test 摘要不是批准，不回填、不执行、不测试、不恢复、不连接模型；`release: false`。
