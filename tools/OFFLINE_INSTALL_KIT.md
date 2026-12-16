# DistillFlow 离线安装套件

只用于 Windows/Linux 的普通用户离线文件安装，Python 3.11 或更新版本。不要用管理员或 root。无需仓库 checkout、Git、项目文件或模型账户。套件不是 Windows 安装程序，不在解包或安装时运行产品。

## 1. 先在套件之外取得并核对两个摘要

**还没解包、还没运行套件内的 Python 时**，先从独立可信的工程发布记录取得外层 ZIP 的 SHA-256，以及原产品 ZIP 的 SHA-256。两者不同。读取此说明应使用已知可信文档的独立副本；如果只有 ZIP 中的一份说明或里面自报的摘要，就先停下。套件中的 `kit-manifest.json` 只是描述成员，不证明套件发布者、数字签名或正式验收。

以下示例中，先把 `Kit` 指向下载的**外层 ZIP 的绝对路径**，把 `OuterPin` 和 `InnerPin` 填成分别取得的 64 位小写十六进制摘要。`Staging` 和 `Workspace` 是不同的、之前不存在的专用私有目录，不能相互包含。

Windows PowerShell：

```powershell
if ($OuterPin -cnotmatch '^[0-9a-f]{64}$' -or $InnerPin -cnotmatch '^[0-9a-f]{64}$') { throw 'Missing independently verified SHA-256 pins' }
$Actual = (Get-FileHash -LiteralPath $Kit -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
if ($Actual -cne $OuterPin) { throw 'Outer kit mismatch: do not extract or execute it' }
if ((Test-Path -LiteralPath $Staging) -or (Test-Path -LiteralPath $Workspace)) { throw 'Use new private directories' }
Expand-Archive -LiteralPath $Kit -DestinationPath $Staging -ErrorAction Stop
$Installer = Join-Path $Staging 'bundle_installer.py'
$Product = Join-Path $Staging 'distillflow-product.zip'
py -3 -I -B -S $Installer verify $Product --sha256 $InnerPin
if ($LASTEXITCODE -ne 0) { throw 'Inner product verification failed' }
New-Item -ItemType Directory -Path $Workspace -ErrorAction Stop | Out-Null
py -3 -I -B -S $Installer init-workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Workspace initialization failed' }
py -3 -I -B -S $Installer install $Product --sha256 $InnerPin --workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Product installation failed' }
```

Linux（在同一个受控 shell 中执行；使用普通账户和系统 `sha256sum`、`unzip`）：

```sh
case "$OuterPin$InnerPin" in *[!0123456789abcdef]*) exit 2;; esac
[ "$(printf %s "$OuterPin" | wc -c)" -eq 64 ] &&
    [ "$(printf %s "$InnerPin" | wc -c)" -eq 64 ] || exit 2
line=$(sha256sum -- "$Kit") || exit 2
[ "${line%% *}" = "$OuterPin" ] || exit 2
[ ! -e "$Staging" ] && [ ! -L "$Staging" ] &&
    [ ! -e "$Workspace" ] && [ ! -L "$Workspace" ] || exit 2
umask 077
unzip "$Kit" -d "$Staging" || exit 2
python3 -I -B -S "$Staging/bundle_installer.py" verify "$Staging/distillflow-product.zip" --sha256 "$InnerPin" || exit 2
mkdir -- "$Workspace" || exit 2
python3 -I -B -S "$Staging/bundle_installer.py" init-workspace "$Workspace" || exit 2
python3 -I -B -S "$Staging/bundle_installer.py" install "$Staging/distillflow-product.zip" --sha256 "$InnerPin" --workspace "$Workspace" || exit 2
```

任一步失败都应停止。不要用套件内部的摘要替换外部摘要，不要修掉现有安装的文件来让它通过。

## 2. 仅在验证并安装之后运行 `doctor`

安装结果应显示 `FILES_INSTALLED_NOT_EXECUTED`。`Bundle` 表示把结果里的 `workspace_relative_path` 拼到已知 `Workspace` 下的实际安装目录。使用普通用户运行已安装的启动器：

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" doctor
```

```sh
python3 -I -B -S "$Bundle/preview/launch.py" doctor
```

`INSTALLED_SOURCE_CONSISTENT`（退出 0）只表示包内来源记录与检查范围内的安装文件一致，不代表签名、启动器本身已认证、任务或正式资格。若恢复安装，使用独立核验的原归档和**新的**专用工作区，安装器不会覆盖已安装版本。后续项目用法见安装目录里的 `preview/QUICKSTART.md`。
