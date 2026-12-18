# DistillFlow 0.66.0 工程候选：离线安装与首个可留结果

本套件内包固定在产品 `eca4147052618cc6786e718a5e75dffb1a1f337b`。这是固定公开合成工程候选，不是 Release、真实项目的运行许可或正式 V1 验收。需要**已有的** Python 3.11 或更新版本；Windows 需本地固定磁盘、普通用户和已安装浏览器，Linux 需非 root、`sha256sum`、`unzip`。领取和核对外部摘要后，不需 Git、检出源码、模型服务、账户或远程访问。Windows 浏览器只连接本机回环界面。

## 1. 先取得可信的外部工程回执和精确套件

本轮未批准公开 ZIP、正式 Release 或原机安装，**没有可推荐的下载件**。以下是候选的离线安装说明，不是安装授权。只有后续明确授权取得这份候选，才在私有本地目录使用准确的 `distillflow-0.66.0-kit.zip`。不从旧 0.31.0 候选、源码 ZIP、缓存或移动分支补替。不从包内说明或清单取外钉，也不把自己刚收到的包的摘要当作外部钉。

| 摘要 | 可信外部核验来源 |
|---|---|
| `OuterPin` | 同轮固定工程回执中精确外套件 SHA-256，同时记录外包字节数 `OuterBytes` 与固定 P/T 提交。先核验 SHA-256 和长度，再打开 ZIP。 |
| `InnerPin` | 035 固定产品 SHA-256：`f8ee200c0c73c70b5c65105178f6a01cff3a334b33de13f2e3c290cf343d9b51`（1,031,845 B，清单 87 项）。 |
| `InstallerPin` | 固定安装器 SHA-256：`68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3`，Git blob `024e02d6a50a38060976c290c11bd53efddc83fe`。 |

外套件只有四个根级普通文件：`INSTALL.md`、`bundle_installer.py`、`distillflow-product.zip`、`kit-manifest.json`。本轮的包外钉由固定 CI 生产段先发出，双端独立重建验证。它不是签名、发布者认证、独立外部保管或正式验收。缺一项、任何不符、路径不可信时停下，不运行、不降级、不中途改钉。

## 2. 双平台：先核验，再安装，再单独运行 `doctor`

预先填好 `Kit`（外 ZIP 的绝对路径）和上节三个外部摘要，以及来自包外回执的 `OuterBytes`。`Staging` 和 `Workspace` 是由你独占的、不存在且互不包含的绝对目录；它们的父目录须已存在，不用链接或共享目录。不以覆盖旧安装解决失败。Windows 用 PowerShell 7；`$PythonExe` 指向已安装的 `python.exe` 绝对路径，在同一个普通用户 PowerShell 会话中执行：

```powershell
$ErrorActionPreference = 'Stop'
foreach ($Pin in @($OuterPin, $InnerPin, $InstallerPin)) {
  if ($Pin -cnotmatch '^[0-9a-f]{64}$') { throw 'Missing independently retained SHA-256 pin' }
}
if ($OuterBytes -lt 1 -or (Get-Item -LiteralPath $Kit).Length -ne $OuterBytes) { throw 'Wrong outer kit length; do not open' }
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
    $Installed.workspace_relative_path -cne 'distillflow-personal-cloud@0.66.0') { throw 'Unexpected installation' }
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
case "$OuterBytes" in ""|*[!0123456789]*) exit 2;; esac
[ "$OuterBytes" -gt 0 ] && [ "$(wc -c < "$Kit")" -eq "$OuterBytes" ] || exit 2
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
Bundle=$Workspace/distillflow-personal-cloud@0.66.0
python3 -I -B -S "$Bundle/preview/launch.py" doctor || exit 2
```

`doctor` 的预期为 `INSTALLED_SOURCE_CONSISTENT` / `INSTALLED_SOURCE_RECORD_ONLY`。它只核安装源一致性，不认证签名、真实任务或正式资格。现有安装不会覆盖。失败保留现场；如需新安装，用同一份已验证的套件和全新私有工作区，不移动或修改旧安装来绕过检查。

## 3. Windows 普通用户：固定公开样例与首份可复核结果

`TaskDir` 必须是同一用户控制的空、已存在、非共享非同步的本地绝对目录，在安装目录之外。不要给原项目、新建临时共享目录或系统路径授权。用第 2 节**同一次安装**的启动器，从另一个目录执行：

```powershell
& $PythonExe -I -B -S $Launch first-task --workdir "$TaskDir"
```

1. 在同一用户的浏览器打开终端给出的本机回环地址，输入当次配对码并批准该固定公开样例的预览。唯一固定改动是 `logic.py::half` 中 `n // 2` 到 `(n + 1) // 2`。不要分享配对码、批准摘要或路径。
2. 仅在同意本次范围时，分别输入当前应用摘要和测试摘要。使用纯整数数据验证，例用 `[2,2]` 与 `[2,3]` 两臂分别为 1/2 与 2/2；只读核验应为 `VERIFIED`。原件不替换，不发布。不能用历史摘要或跳过当前确认。
3. 核验不自动写留存件。仅在你另行选择 **留存** 并看到 `SAVED` 时，从 `TaskDir` 找到页面给出的相对路径 `df24-…/task-result.json`，独立记下页面给出的确切 SHA-256。选择停止，等本进程退出。若出现 `FAILED`、`UNKNOWN` 或异常，保留现场，不自动补偿、重试，也不把已验证当成已留存。

另开一个进程，用同一安装的只读核对入口。`ResultFile` 是刚才生成的那一个已知小文件的绝对路径，在安装目录外，`SavedSHA256` 为前一步另存摘要：

```powershell
& $PythonExe -I -B -S $Launch workspace --review-result --file "$ResultFile" --sha256 "$SavedSHA256"
```

配对后应看到 `MATCH`、相同摘要和原版/候选的两行预期与实测；页面只供审阅和停止，不重新运行任务、修改结果、恢复权限或发送模型请求。`UNVERIFIED` 不会升级：内容一致不证明作者、真实来源、次数或独立保管。摘要错误或留存件不符即停。

Linux 路径止于第 2 节的非 root 安装及 `doctor`；`first-task` 拒绝并返回 `FIRST_TASK_WORKDIR_HOLD`，不启动 Windows 工作台，也不写所选任务目录。本轮不在两平台之间转送包或留存结果。

## 工程复核（不等于分发）

在获授权的现有 GitHub Runner，从本轮执行提交 T 的分离检出执行同一 T 中的构建器。此处不内置 T 的自引用或外包摘要 O；从固定 CI 元数据获取。历史 0.31.0 的指南、构建指令及固定证据不改。

```text
python -B -S tools/build_personal_cloud_install_kit.py --output <新 ZIP> --candidate-commit eca4147052618cc6786e718a5e75dffb1a1f337b --kit-source-commit <固定 T> --guide-source tools/OFFLINE_INSTALL_KIT_076.md
```
