# DistillFlow 0.31.0 工程候选：离线安装与首个可留结果

本套件内包固定在产品 `b898165a4e5dff57dbfadcb7b02375e7522072b8`。这是固定公开合成工程候选，不是 Release、真实项目的运行许可或正式 V1 验收。需要**已有的** Python 3.11 或更新版本；Windows 需本地固定磁盘、普通用户和已安装浏览器，Linux 需非 root、`sha256sum`、`unzip`。领取和核对外部摘要后，不需 Git、检出源码、模型服务、账户或远程访问。Windows 浏览器只连接本机回环界面。

## 1. 先取得可信的外部工程回执和精确套件

若本轮工程归档仍标注公开领取 HOLD，则**没有可推荐的下载件**。不从旧 0.16.0 / 0.19.0 候选、GitHub 自动下载源码 ZIP、缓存或最新分支补替。仅在归档明确批准并给出经过验证的固定链接时，保存那个文件（`distillflow-0.31.0-kit.zip`）到私有本地目录；核对链接所含完整提交名、固定外包摘要和产品/工具版本。正常普通 Git 文件下载没有外加 Actions 运输 ZIP。不要从包内的说明、清单或收件方重新计算所见摘要来替代可信的外部钉。

| 摘要 | 可信外部核验来源 |
|---|---|
| `OuterPin` | 同轮固定工程回执中精确外套件 SHA-256，关联 035 产品与 036 工具源码提交。先验证，再打开 ZIP。 |
| `InnerPin` | 035 固定产品 SHA-256：`1f4f4693fb886b47f9e221bd622c356657e9b00178dee66ca1cb945cac5f915b`（796816 B，77 项 payload）。 |
| `InstallerPin` | 固定安装器 SHA-256：`68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3`，Git blob `024e02d6a50a38060976c290c11bd53efddc83fe`。 |

外套件只有四个根级普通文件：`INSTALL.md`、`bundle_installer.py`、`distillflow-product.zip`、`kit-manifest.json`。包外钉验证所取字节，非签名或发布者认证。缺一项、任何不符、路径不可信时停下，不运行、不降级、不中途改钉。

## 2. 双平台：先核验，再安装，再单独运行 `doctor`

预先填好 `Kit`（外 ZIP 的绝对路径）和上节三个外部摘要。`Staging` 和 `Workspace` 是由你独占的、不存在且互不包含的绝对目录；它们的父目录须已存在，不用链接或共享目录。不以覆盖旧安装解决失败。Windows 用 PowerShell 7；`$PythonExe` 指向已安装的 `python.exe` 绝对路径，在同一个普通用户 PowerShell 会话中执行：

```powershell
$ErrorActionPreference = 'Stop'
foreach ($Pin in @($OuterPin, $InnerPin, $InstallerPin)) {
  if ($Pin -cnotmatch '^[0-9a-f]{64}$') { throw 'Missing independently retained SHA-256 pin' }
}
if ((Get-FileHash -LiteralPath $Kit -Algorithm SHA256).Hash.ToLowerInvariant() -cne $OuterPin) { throw 'Wrong outer kit; do not open' }
if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Workspace)) { throw 'Use new private folders' }
$MemberNames = @('INSTALL.md','bundle_installer.py','distillflow-product.zip','kit-manifest.json')
$Zip = [IO.Compression.ZipFile]::OpenRead($Kit)
try {
  if ($Zip.Entries.Count -ne 4) { throw 'Unexpected kit members' }
  $Seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
  foreach ($Entry in $Zip.Entries) {
    if ($MemberNames -cnotcontains $Entry.FullName -or $Entry.Name -cne $Entry.FullName -or
        !$Seen.Add($Entry.FullName) -or $Entry.Length -lt 1 -or $Entry.Length -gt 1572864 -or
        ($Entry.ExternalAttributes -shr 16 -band 0xf000) -ne 0x8000) { throw 'Unexpected kit member' }
  }
} finally { $Zip.Dispose() }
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
    $Installed.workspace_relative_path -cne 'distillflow-personal-cloud@0.31.0') { throw 'Unexpected installation' }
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
names=$(unzip -Z1 "$Kit") || exit 2
[ "$names" = 'INSTALL.md
bundle_installer.py
distillflow-product.zip
kit-manifest.json' ] || exit 2
unzip -q "$Kit" -d "$Staging" || exit 2
for name in INSTALL.md bundle_installer.py distillflow-product.zip kit-manifest.json; do
  [ -f "$Staging/$name" ] && [ ! -L "$Staging/$name" ] || exit 2
done
Installer=$Staging/bundle_installer.py; Product=$Staging/distillflow-product.zip
[ "$(sha "$Product")" = "$InnerPin" ] && [ "$(sha "$Installer")" = "$InstallerPin" ] || exit 2
python3 -I -B -S -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 2)' || exit 2
python3 -I -B -S "$Installer" verify "$Product" --sha256 "$InnerPin" || exit 2
mkdir -- "$Workspace" || exit 2
python3 -I -B -S "$Installer" init-workspace "$Workspace" || exit 2
python3 -I -B -S "$Installer" install "$Product" --sha256 "$InnerPin" --workspace "$Workspace" || exit 2
# 确认回执是 FILES_INSTALLED_NOT_EXECUTED，摘要正确且相对路径为下列固定标签。
Bundle=$Workspace/distillflow-personal-cloud@0.31.0
python3 -I -B -S "$Bundle/preview/launch.py" doctor || exit 2
```

`doctor` 的预期为 `INSTALLED_SOURCE_CONSISTENT` / `INSTALLED_SOURCE_RECORD_ONLY`。它只核安装源一致性，不认证签名、真实任务或正式资格。现有安装不会覆盖。失败保留现场；如需新安装，用同一份已验证的套件和全新私有工作区，不移动或修改旧安装来绕过检查。

## 3. Windows 普通用户：公开样例与首份可留结果

用另一个本人控制、非共享非同步的**本地持久**目录 `$PrivateLocalFolder`（已存在，安装目录之外）启动。不要在原项目或临时清理目录做演示。不需先创建源文件或准备规格，应用只操作自己生成的固定公开样例和隔离副本。

```powershell
Push-Location -LiteralPath $PrivateLocalFolder
try { & $PythonExe -I -B -S $Launch workspace --half --keep-result } finally { Pop-Location }
```

1. 在同一用户的浏览器打开终端显示的本机回环地址，输入当次配对码，仅对这个公开样例批准快照并查看预览。不要将配对码、授权或路径发送给别人。看到的唯一固定改动应是 `logic.py::half` 中 `n // 2` 变为 `(n + 1) // 2`。
2. 只有同意本次范围时，按界面要求分别输入当前的应用和测试摘要，完成隔离副本修改及两臂验证。不要用旧摘要、预填确认或换样例；不想继续时选停止。预期原版 [2,2] 为 1/2、候选 [2,3] 为 2/2，且同一事务只读核验为 `VERIFIED`，原件不替换、不发布。
3. 只有主动使用了留存参数并出现 `SAVED`，才另行记下页面相对位置 `df24-…/task-result.json` 和确切文件 SHA-256。正常停止，等待工作台退出，再从启动目录取件。若显示 `FAILED`、`UNKNOWN` 或连接/输出异常，保留现场：可能有暂存件，不能假定未写，不重试、补偿或将已有验证冒充已留存。

## 4. 两端从另一进程只读核对

另一套完成第 2 节安装的副本只需这一份交接文件和可选的另存摘要，不需要原目录、交易库、浏览器、原批准或重跑。将 `ResultFile` 指向可信本地普通文件绝对路径，且在安装目录之外；`SavedSHA256` 是第 3 节另存的确切摘要。

```powershell
& $PythonExe -I -B -S $Launch task-result-review --file "$ResultFile" --sha256 "$SavedSHA256"
```
```sh
python3 -I -B -S "$Bundle/preview/launch.py" task-result-review --file "$ResultFile" --sha256 "$SavedSHA256"
```

Linux 只做安装和这里的核读，不运行 Windows 工作台。预期 `TASK_RESULT_REVIEW`，内容与固定原文、差异和两臂实测一致；`pin=MATCH` 只说明字节匹配，`origin=UNVERIFIED` 始终不认证作者、唯一运行、来源、权限或独立保管。没有另存摘要时可省去 `--sha256`，只核内容内部一致性；摘要不符、文件变动或范围不明则停下。交接件不提供执行、恢复批准、模型发送或正式验收能力。

## 工程复核与过期后的找回

普通使用者不用构建。工程复核者可在现有受控标准 Runner，用固定 036 工具源码提交和上述固定产品，运行现有 `tools/build_personal_cloud_install_kit.py --output <全新 ZIP> --candidate-commit <固定产品> --kit-source-commit <固定工具提交>`，以原回执的外包钉核实字节。不要换产品、重算目标签名或在缺少授权时分发。这条复现方法不是永久下载或对外公开授权。
