# DistillFlow 0.79.0 工程候选：离线安装与首个可留结果

本套件内包固定在产品 `1a109aea00d607fe49f98037220326a06335f579`。这是固定公开合成工程候选，不是 Release、真实项目的运行许可或正式 V1 验收。需要**已有的** Python 3.11 或更新版本；Windows 需本地固定磁盘、普通用户，Linux 需非 root、`sha256sum`、`unzip`。领取和核对外部摘要后，不需 Git、检出源码、模型服务、账户或远程访问。本流程只用命令行，不需要浏览器。

## 1. 先取得可信的外部工程回执和精确套件

本轮未批准公开 ZIP、正式 Release 或原机安装，**没有可推荐的下载件**。以下是候选的离线安装说明，不是安装授权。只有后续明确授权取得这份候选，才在私有本地目录使用准确的 `distillflow-0.79.0-kit.zip`。不从旧 0.31.0 候选、源码 ZIP、缓存或移动分支补替。不从包内说明或清单取外钉，也不把自己刚收到的包的摘要当作外部钉。

| 摘要 | 可信外部核验来源 |
|---|---|
| `OuterPin` | 同轮固定工程回执中精确外套件 SHA-256，同时记录外包字节数 `OuterBytes` 与固定 P/T 提交。先核验 SHA-256 和长度，再打开 ZIP。 |
| `InnerPin` | 093 固定产品 SHA-256：`5b63ebd68cd20c95fe83845276b34714cf708cb3878b21293568cc062757d35f`（1,089,403 B，清单 88 项）。 |
| `InstallerPin` | 固定安装器 SHA-256：`68420946ac158e5dcdfd57722d19e49fb4d61e08fb89dd59e326d2de03627ba3`，Git blob `024e02d6a50a38060976c290c11bd53efddc83fe`。 |

外套件只有四个根级普通文件：`INSTALL.md`、`bundle_installer.py`、`distillflow-product.zip`、`kit-manifest.json`。包外钉由本轮固定 CI 生产段先发出，双端独立重建验证。它不是签名、发布者认证、独立外部保管或正式验收。缺一项、任何不符、路径不可信时停下，不运行、不降级、不中途改钉。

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
    $Installed.workspace_relative_path -cne 'distillflow-personal-cloud@0.79.0') { throw 'Unexpected installation' }
$Bundle = Join-Path $Workspace $Installed.workspace_relative_path
$Launch = Join-Path $Bundle 'preview\launch.py'
$Doctor = & $PythonExe -I -B -S $Launch doctor
if ($LASTEXITCODE -ne 0) { throw 'Installed source check failed' }
$Doctor = $Doctor | ConvertFrom-Json
if ($Doctor.status -cne 'INSTALLED_SOURCE_CONSISTENT' -or $Doctor.scope -cne 'INSTALLED_SOURCE_RECORD_ONLY') { throw 'Unexpected doctor result' }
```

Linux 用非 root 账户，在受控 shell 中执行；使用系统的 `sha256sum`、`unzip` 与已安装的 `python3`：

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
Bundle=$Workspace/distillflow-personal-cloud@0.79.0
Launch=$Bundle/preview/launch.py
python3 -I -B -S "$Launch" doctor || exit 2
```

`doctor` 的预期为 `INSTALLED_SOURCE_CONSISTENT` / `INSTALLED_SOURCE_RECORD_ONLY`。它只核安装源一致性，不认证签名、真实任务或正式资格。现有安装不会覆盖。失败保留现场；如需新安装，用同一份已验证的套件和全新私有工作区，不移动或修改旧安装来绕过检查。

## 3. 自编一份离线任务和三份核验材料

在安装、Git、共享及托管目录之外的自有普通目录准备文件，使用绝对路径、UTF-8 无 BOM。下面是格式示例，不是必选样例。任务与材料均应为你有权处理的合成数据；可换目标、要求、函数和小整数，只用当前有限整数表达式、单行替换和有序案例，不允许执行完整 Python 源文件。

- `task.txt`（按两行输入）：`Goal: Compare two shelf counts.` 和 `Requirement: Keep the example order.`。
- `baseline.txt`（按两行输入，第二行缩进）：`def shelf(n):` 和 `    return n + 4`。
- `proposal.json`：`{"before":"n + 4","after":"n + 2"}`。替换必须唯一命中原返回表达式，两个字符串不同、单行可打印 ASCII。
- `policy-match.json`：`{"schema":"DF-INTEGER-REVIEW/1","target":"shelf","signature":["n"],"cases":[{"inputs":[2],"expected":4},{"inputs":[3],"expected":5}]}`。另存 `policy-mismatch.json`，例如只把第二项 expected 改成 6。用例保持顺序，不重复输入组合；变量、函数名和签名一致。

分别计算并在你自己信任的本地位置记下每个完整文件的 SHA-256。Windows 可用 `(Get-FileHash -Algorithm SHA256 -LiteralPath $File).Hash.ToLowerInvariant()`，Linux 用前面的 `sha "$File"`。下面的 `ABS_...` 和 `..._PIN` 是你替换的绝对路径和独立留存摘要，不是字面值。所有命令用刚装好的 `preview/launch.py` 与 `-I -B -S` 启动。

## 4. 从原任务制作可保留草稿，再从草稿核验

用下面的**调用者侧**二进制捕获方法运行将要留存的命令。它只显式保存该次子进程的 stdout；不转码、不覆盖文件，进程退出码不符或有 stderr 就停止，不写目标。产品不自动留存。不要用可能把字节改成文本的 PowerShell 重定向。

Linux 在当前 shell 定义此函数：

```sh
capture() { python3 -I -B -S -c 'import subprocess,sys; from pathlib import Path; out,expected,launcher,*args=sys.argv[1:]; run=subprocess.run([sys.executable,"-I","-B","-S",launcher,*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False); assert run.returncode==int(expected) and run.stdout and not run.stderr, "Unexpected status; no bytes saved"; p=Path(out); f=p.open("xb"); f.write(run.stdout); f.close()' "$1" "$2" "$Launch" "${@:3}"; }
```

上面的调用者函数使用 Bash，请在 Bash 中运行。Windows PowerShell 7 使用相同的 Python 标准库逻辑：

```powershell
function Capture-Bytes {
  if ($args.Count -lt 3) { throw 'Supply new output, expected exit, and command with options' }
  $OutFile, $ExpectedExit = $args[0], $args[1]
  $Arguments = @($args[2..($args.Count - 1)])
  & $PythonExe -I -B -S -c 'import subprocess,sys; from pathlib import Path; out,expected,launcher,*args=sys.argv[1:]; run=subprocess.run([sys.executable,"-I","-B","-S",launcher,*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False); assert run.returncode==int(expected) and run.stdout and not run.stderr, "Unexpected status; no bytes saved"; p=Path(out); f=p.open("xb"); f.write(run.stdout); f.close()' $OutFile $ExpectedExit $Launch @Arguments
  if ($LASTEXITCODE -ne 0) { throw 'No output saved; inspect the attempt without overwriting evidence' }
}
```

Linux 的安装命令已设 `Launch`；Windows 已设 `$Launch` 和 `$PythonExe`。调用 `capture ABS_CAPSULE 0 ...`（Windows 用 `Capture-Bytes ABS_CAPSULE 0 ...`），后面放这个命令和全部参数，不再重复 Python 启动前缀：

```text
task-intent-prepare --file ABS_TASK --sha256 TASK_PIN --retain-draft
```

记录完整草稿文件摘要（含原生行尾）。把 **原 task.txt** 移到自有备份目录，不要重写或替代旧文件。此后所有步骤留在同一安装实例，无需原任务在原地。草稿含完整原文，Base64 不是加密，不放进日志、仓库或共享区。

分别针对匹配策略和不匹配策略，通过同一安装的启动器**直接**运行下面的预览；供应该策略的自己的 `POLICY_PIN`。检查状态 `BINDING_PREVIEW`，把本次 `binding_sha256` 另行记为对应的 `BINDING_PIN`，不要把草稿摘要误当绑定摘要。预览只收各角色摘要，并不读取三份材料路径：

```text
integer-data-review --binding-preview --draft-capsule ABS_CAPSULE --draft-capsule-sha256 CAPSULE_PIN --baseline-sha256 BASELINE_PIN --proposal-sha256 PROPOSAL_PIN --policy-sha256 POLICY_PIN
```

明确选择每次的三份材料和此前对应的摘要、绑定。对当前匹配策略用 `capture ABS_MATCH_RESULT 0 ...`；对测试不匹配的策略用 `capture ABS_MISMATCH_RESULT 3 ...`（Windows 用 `Capture-Bytes`）。把以下参数追加在捕获调用后。0 是本次案例匹配，3 是真实不匹配，2 是拒绝或不能继续，不能当结果留存。两份结果使用各自从未存在的路径：

```text
integer-data-review --bound-evaluate --draft-capsule ABS_CAPSULE --draft-capsule-sha256 CAPSULE_PIN --baseline-sha256 BASELINE_PIN --proposal-sha256 PROPOSAL_PIN --policy-sha256 POLICY_PIN --expected-binding-sha256 BINDING_PIN --baseline ABS_BASELINE --proposal ABS_PROPOSAL --policy ABS_POLICY
```

## 5. 用新进程读回这次真正留存的判定

由调用者分别记录本次两份原始输出的完整 SHA-256（包含末尾 LF）；保留原件并把基线、提案和两份策略都移出原路径。以同安装启动新的只读进程，输入之前独立记录的其中一份摘要：

```text
task-bound-verdict-readback --file ABS_RESULT --expected-sha256 RETAINED_RESULT_PIN
```

如需比较逐字输出，把读回 stdout **另存新文件**：用第 4 节捕获方式并传入相应期望码 0 或 3，核对新文件和留存原文件的 SHA-256。错误摘要应退出 2，不能得到判定。读回不运行核验或所选源码、不改文件、不发送；摘要只能确认选定字节匹配，不证明历史来源、授权、用例覆盖、真实模型表现或正式资格。这里的用户操作由你显式执行；软件不会替你自动写入、转移或发表资料。
