# DistillFlow 离线安装套件：核对第一份离线预览的编辑意图

此套件装的是固定产品 `3d8e1dba9a6acf8223941464a2e76a8d7e664898`（0.19.0）。普通账户已安装 Python 3.11 或更新版本即可读这个离线流程；无需管理员、root、Git、仓库、模型账户或连接网络。Windows 可用一份固定公开合成样例，演示准备时的任务与预览时的任务是否一致；Linux 到安装检查为止，没有 Windows 原生 FILE 演示。本套件不是安装程序、正式发布或 V1 验收。

## 1. 先在套件之外取得三个固定摘要

用可信固定工程归档里的**独立副本**读本说明，在打开 ZIP 或运行任何随包代码之前取得下面三项。没有可信外部副本、缺项、不能把外钉对应到确切套件，或任一摘要不符：停止。不用 ZIP 中的说明或 `kit-manifest.json` 自证，不用重新计算后的摘要替代应核验值。

| 摘要 | 从哪里取得 |
|---|---|
| `OuterPin` | 本轮 `DF6-W14-OFFLINE-KIT-INTENT-FIRST-USE-023` 固定工程回执中的外层 SHA-256（对照工具提交、内包提交和 Actions run）。先验这层，才查看或解开外层 ZIP。 |
| `InnerPin` | 022 固定工程回执的内包 SHA-256：`bcd54a8ba276a2a75f1f4ee74ae5d4599ca9816eb0b497cefe20e3b190b0c09f`。 |
| `InstallerPin` | 固定原装 `bundle_installer.py` 的外部 SHA-256：`68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3`；对应 Git blob `024e02d6a50a38060976c290c11bd53efddc83fe`。 |

外包只应有 `INSTALL.md`、`bundle_installer.py`、`distillflow-product.zip`、`kit-manifest.json`。外层 SHA-256 来自包外的可重复构建结果，不是签名。固定回执分别注明内包产品提交与套件工具提交；团队可用回执里的两枚提交复建，普通使用者不需要 Git。没有持续下载地址；可从可信提供方取得由这两枚提交复建的套件。包内清单用于检查一致性，不能证明发布者或来源独立。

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
    $Installed.workspace_relative_path -cne 'distillflow-personal-cloud@0.19.0') { throw 'Unexpected installation' }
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
Bundle=$Workspace/distillflow-personal-cloud@0.19.0
python3 -I -B -S "$Bundle/preview/launch.py" doctor || exit 2
```

Linux 应看到 `INSTALLED_SOURCE_CONSISTENT` / `INSTALLED_SOURCE_RECORD_ONLY`，然后停止。`doctor` 只核对已安装文件与包内来源记录，不认证启动器本身、签名、真实任务或正式资格。失败时保留现场；如需重装，用独立核验的套件和**新的**专用工作区，不移动或修改现有安装来让检查通过。

## 3. 仅 Windows：用 A 核对首份预览，再验证替换后的 B 被拒绝

使用同一次普通用户安装里的 `$Launch`，不改安装目录。把 `$Fixture` 指向新建的空私有文件夹，将 `$Evidence` 设为另一个空私有文件夹。两者是安装目录之外的绝对本地固定磁盘路径，不互相包含，也不使用项目目录或链接。下文在 `$Evidence` 内用独立新文件留存摘要和证据；它不属于准备目录。`$Work` 由 `prepare` 新建，不预先创建。

```powershell
$Source = Join-Path $Fixture 'main.py'
$Work = Join-Path $Fixture 'prepare-a'
$PinRecord = Join-Path $Evidence 'retained-a.json'
$PreviewA = Join-Path $Evidence 'preview-a.json'
$SpecB = Join-Path $Evidence 'spec-b-copy.json'
$BlockedB = Join-Path $Evidence 'preview-b-must-not-exist.json'
foreach ($Path in @($Source,$Work,$PinRecord,$PreviewA,$SpecB,$BlockedB)) {
  if (Test-Path -LiteralPath $Path) { throw 'Use unused private fixture and evidence locations' }
}
$A = 'Keep the public sample output unchanged.'
$B = 'Increase the public sample output by one.'
$SourcePin = '1eaf1cc21713ab5447e61ce5337517a900e1c12b96855a5e3281fb6d710d488f'
$Utf8 = [Text.UTF8Encoding]::new($false)
[IO.File]::WriteAllBytes($Source, $Utf8.GetBytes("def bump(n):`n    return n - 1`n"))
if ((Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant() -cne $SourcePin) { throw 'Wrong fixed fixture' }
$P = & $PythonExe -I -B -S $Launch prepare --source $Source --sha256 $SourcePin --length 30 `
  --project fixture-prepared-intent-022 --symbol bump --task $A --work $Work `
  --approve-local-snapshot --retain-edit-intent-pin
if ($LASTEXITCODE -ne 0) { throw 'Prepare halted; keep any existing audit evidence' }
$P = $P | ConvertFrom-Json
if ($P.status -cne 'PREPARED' -or $P.authorized_dispatch -ne $false -or
    $P.manifest_sha256 -cnotmatch '^[0-9a-f]{64}$' -or $P.edit_intent_sha256 -cnotmatch '^[0-9a-f]{64}$') { throw 'No complete retained pins' }
$Retained = @{manifest_sha256=$P.manifest_sha256; edit_intent_sha256=$P.edit_intent_sha256}
$Bytes = $Utf8.GetBytes(($Retained | ConvertTo-Json -Compress))
$Writer = [IO.File]::Open($PinRecord, [IO.FileMode]::CreateNew)
try { $Writer.Write($Bytes, 0, $Bytes.Length) } finally { $Writer.Dispose() }
$SpecAHash = (Get-FileHash -LiteralPath $P.spec -Algorithm SHA256).Hash.ToLowerInvariant()
$V = & $PythonExe -I -B -S $Launch preview --spec $P.spec --manifest-sha256 $Retained.manifest_sha256 `
  --expected-edit-intent-sha256 $Retained.edit_intent_sha256 --out $PreviewA
if ($LASTEXITCODE -ne 0) { throw 'Bound preview halted; do not omit the pin to retry' }
$V = $V | ConvertFrom-Json
$Artifact = Get-Content -Raw -LiteralPath $PreviewA | ConvertFrom-Json
$Request = $Artifact.request_utf8 | ConvertFrom-Json
$LiteralTask = "--- Task ---`n$A`nEdit only the body of top-level function bump in main.py."
$Sha = [Security.Cryptography.SHA256]::Create()
try { $RequestSha = [BitConverter]::ToString($Sha.ComputeHash($Utf8.GetBytes($Artifact.request_utf8))).Replace("-", "").ToLowerInvariant() }
finally { $Sha.Dispose() }
if ($V.status -cne 'PREVIEW' -or $Request.messages.Count -ne 1 -or $Request.messages[0].role -cne 'user' -or
    !$Request.messages[0].content.Contains($LiteralTask) -or $RequestSha -cne $V.request_sha256 -or
    (Get-FileHash -LiteralPath $PreviewA -Algorithm SHA256).Hash.ToLowerInvariant() -cne $V.artifact_sha256) { throw 'Unexpected bounded preview' }
```

接下来只对**此公开样例**的规格副本替换任务，不改原规格、两枚留存摘要、原件或快照。下方 Python 包装器仅用来分别检查启动器的 stdout、stderr 和退出码；它仍运行同一个已安装的 `preview`，不访问模型。

```powershell
$Copy = Get-Content -Raw -LiteralPath $P.spec | ConvertFrom-Json
$Copy.task = $B
$Bytes = $Utf8.GetBytes(($Copy | ConvertTo-Json -Depth 24 -Compress))
$Writer = [IO.File]::Open($SpecB, [IO.FileMode]::CreateNew)
try { $Writer.Write($Bytes, 0, $Bytes.Length) } finally { $Writer.Dispose() }
@'
import json, subprocess, sys
from pathlib import Path
launch, copied_spec, catalog, intent, output = sys.argv[1:]
p = subprocess.run([sys.executable, "-I", "-B", "-S", launch, "preview",
                    "--spec", copied_spec, "--manifest-sha256", catalog,
                    "--expected-edit-intent-sha256", intent, "--out", output],
                   stdin=subprocess.DEVNULL, capture_output=True, timeout=45)
wanted = {"status": "HOLD", "error": "EDIT_INTENT_PIN_UNAVAILABLE", "authorized_dispatch": False}
if (p.returncode != 2 or p.stdout or len(p.stderr.splitlines()) != 1
        or json.loads(p.stderr) != wanted or Path(output).exists()):
    raise SystemExit("Unexpected edited-task result")
print("HOLD: EDIT_INTENT_PIN_UNAVAILABLE")
'@ | & $PythonExe -I -B -S - $Launch $SpecB $Retained.manifest_sha256 $Retained.edit_intent_sha256 $BlockedB
if ($LASTEXITCODE -ne 0) { throw 'Unexpected refusal outcome; stop and keep files' }
if ((Get-FileHash -LiteralPath $P.spec -Algorithm SHA256).Hash.ToLowerInvariant() -cne $SpecAHash -or
    (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant() -cne $SourcePin) { throw 'Original fixture changed' }
```

预期 A 得到 `PREVIEW`，B 退出 2 且没有新预览。到这里停止：不执行隔离计划、不应用、不测试、不发送、不恢复、不连模型。若缺钉、校验不符或结果不明，停止核查；不要从待验件重算、换摘要或省参降级。两枚摘要用于显式一致性检查，不是实际授权、独立见证、抗回滚或正式验收；省略意图选项不会检测此变化。
