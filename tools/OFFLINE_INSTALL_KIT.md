# DistillFlow 0.91.0：离线安装、保留首份本地核验结果

这是未发布的候选套件，不是下载授权、签名、正式验收或真实项目的运行许可。Windows 普通用户可走完整路径；Linux 非 root 只支持本说明的安装与诊断。需要已有 Python 3.11 或更新版本；取到套件与可信的外部回执后无需 Git、浏览器、模型或网络。

## 1. 取得外部摘要，核验并解开四文件套件

使用另行可信交付的回执中的 `OuterPin`、`InnerPin`、`InstallerPin`。不要使用包内清单、从收到的文件临时重算的值或其他发布物代替。固定产品为 `f093d91864749e90d5b3dc18db8f66a81e12070f`；它对应的外部内包钉为 `c899fde598dcc5609d60ea62f9f678e90ed095da08be097f3aa9f86ab3761982`。同一内包可搭配不同的外置安装器。请从同一份独立取得、已核对的套件回执成对取用 `OuterPin` 和 `InstallerPin`：不要把历史套件的安装器摘要用于新版外包，也不要从本页的说明推断它们。生产回执是构建记录，不是信任或发布授权。

以下命令中的变量请先赋值。把 `Kit` 指向收到的外 ZIP，`Staging` 和 `Workspace` 指向不同、互不包含、尚不存在的绝对目录。父目录应由当前普通帐号独占、非共享、没有链接或重解析；不要覆盖旧安装。Windows 将 `PythonExe` 设为已有 Python 的完整绝对路径；Linux 下通常可设为系统安装的 `python3`。核验代码只用标准库：先比对实际有界外包字节，再打开同一缓冲区的 ZIP，只接受四个有界的根级普通成员，匹配独立内包和安装器摘要以后才解包。

**Windows PowerShell 7.3 或更新版本：**先运行下方两行（保留原生 Python 参数中的引号），再以 `& $PythonExe` 开头，复制下列完整命令；Linux shell 则仅把第一行的 `& $PythonExe` 换成 `"$PythonExe"`，并在命令末尾加 `|| exit 2`。

```powershell
if ($PSVersionTable.PSVersion -lt [version]'7.3') { throw 'PowerShell 7.3+ required' }
$PSNativeCommandArgumentPassing = 'Standard'
```

```text
& $PythonExe -I -B -S -c '
import hashlib, io, pathlib, re, stat, sys, zipfile
kit, target = map(pathlib.Path, sys.argv[1:3])
outer, inner, installer = sys.argv[3:6]
def need(ok):
    if not ok:
        raise SystemExit("HOLD: offline kit did not verify")
def sha(data):
    return hashlib.sha256(data).hexdigest()
need(len(sys.argv) == 6 and kit.is_absolute() and target.is_absolute())
need(all(re.fullmatch("[0-9a-f]{64}", p) for p in (outer, inner, installer)))
with kit.open("rb") as f:
    raw = f.read(34 * 1024 * 1024 + 1)
need(len(raw) <= 34 * 1024 * 1024 and sha(raw) == outer)
limits = {"INSTALL.md": 65536, "bundle_installer.py": 262144,
          "distillflow-product.zip": 32 * 1024 * 1024, "kit-manifest.json": 65536}
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    entries = z.infolist()
    need(len(entries) == 4 and {e.filename for e in entries} == limits.keys())
    need(all(e.orig_filename == e.filename and not e.is_dir()
             and stat.S_IFMT(e.external_attr >> 16) == stat.S_IFREG
             and e.compress_type == zipfile.ZIP_STORED
             and 0 < e.file_size <= limits[e.filename] for e in entries))
    files = {}
    for entry in entries:
        with z.open(entry) as f:
            data = f.read(limits[entry.filename] + 1)
        need(len(data) == entry.file_size)
        files[entry.filename] = data
need(sha(files["distillflow-product.zip"]) == inner and sha(files["bundle_installer.py"]) == installer)
target.mkdir(mode=0o700, exist_ok=False)
for name, data in files.items():
    with (target / name).open("xb") as f:
        need(f.write(data) == len(data))
' "$Kit" "$Staging" "$OuterPin" "$InnerPin" "$InstallerPin"
```

PowerShell 在解包命令之后立即执行 `if ($LASTEXITCODE -ne 0) { throw 'Offline kit verification failed' }`。任何非零退出或异常都停止。即使局部解包留下文件，也不续跑或覆盖。四文件是 `INSTALL.md`、`bundle_installer.py`、`distillflow-product.zip`、`kit-manifest.json`；包内清单只供核对记录，不是摘要来源。摘要匹配只证明收到的字节符合持有的钉，不证明发布者或来源。

## 2. 用外置安装器安装，并在首次运行前核对安装树

以下路径使用上一步认证过的安装器与内包；若退出非零、摘要/标签不符，或任何输入已更换或不可信，不执行下一条。

**Windows（PowerShell）**：

```powershell
$ErrorActionPreference = 'Stop'
$Installer = Join-Path $Staging 'bundle_installer.py'
$Product = Join-Path $Staging 'distillflow-product.zip'
if ((Get-FileHash -LiteralPath $Product -Algorithm SHA256).Hash.ToLowerInvariant() -cne $InnerPin -or
    (Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash.ToLowerInvariant() -cne $InstallerPin) { throw 'Staged bytes changed' }
$Label = 'distillflow-personal-cloud@0.91.0'
$Archive = & $PythonExe -I -B -S $Installer verify $Product --sha256 $InnerPin
if ($LASTEXITCODE -ne 0 -or ($Archive | ConvertFrom-Json).status -cne 'VERIFIED_NOT_INSTALLED') { throw 'Archive verification failed' }
New-Item -ItemType Directory -Path $Workspace | Out-Null
$Init = & $PythonExe -I -B -S $Installer init-workspace $Workspace
if ($LASTEXITCODE -ne 0 -or ($Init | ConvertFrom-Json).status -cne 'WORKSPACE_READY') { throw 'Workspace initialization failed' }
$Installed = & $PythonExe -I -B -S $Installer install $Product --sha256 $InnerPin --workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Install failed' }
$Installed = $Installed | ConvertFrom-Json
if ($Installed.status -cne 'FILES_INSTALLED_NOT_EXECUTED' -or $Installed.sha256 -cne $InnerPin -or $Installed.workspace_relative_path -cne $Label) { throw 'Unexpected installation' }
$Tree = & $PythonExe -I -B -S $Installer verify-installed $Product --sha256 $InnerPin --workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Installation verification failed; do not run installed code' }
$Tree = $Tree | ConvertFrom-Json
if ($Tree.status -cne 'INSTALLED_TREE_MATCH' -or $Tree.scope -cne 'PINNED_PACKAGE_TREE_AT_CHECK_TIME' -or
    $Tree.sha256 -cne $InnerPin -or $Tree.workspace_relative_path -cne $Label) { throw 'Unexpected installation verification' }
$Bundle = Join-Path $Workspace 'distillflow-personal-cloud@0.91.0'
$Launch = Join-Path $Bundle 'preview\launch.py'
$Doctor = & $PythonExe -I -B -S $Launch doctor
if ($LASTEXITCODE -ne 0) { throw 'Installed diagnosis failed' }
$Doctor = $Doctor | ConvertFrom-Json
if ($Doctor.status -cne 'INSTALLED_SOURCE_CONSISTENT' -or $Doctor.scope -cne 'INSTALLED_SOURCE_RECORD_ONLY') { throw 'Unexpected diagnosis' }
```

**Linux（非 root）**：

```sh
umask 077
Installer="$Staging/bundle_installer.py"
Product="$Staging/distillflow-product.zip"
sha() { value=$(sha256sum < "$1") || return 2; printf '%s\n' "${value%% *}"; }
[ "$(sha "$Product")" = "$InnerPin" ] && [ "$(sha "$Installer")" = "$InstallerPin" ] || exit 2
Label=distillflow-personal-cloud@0.91.0
check() {
  reply=$1; shift
  printf '%s\n' "$reply" | "$PythonExe" -I -B -S -c '
import json, sys
row = json.load(sys.stdin)
if any(row.get(k) != v for k, v in (a.split("=", 1) for a in sys.argv[1:])):
    raise SystemExit(2)
' "$@"
}
Archive=$("$PythonExe" -I -B -S "$Installer" verify "$Product" --sha256 "$InnerPin") || exit 2
check "$Archive" status=VERIFIED_NOT_INSTALLED || exit 2
mkdir -- "$Workspace" || exit 2
Init=$("$PythonExe" -I -B -S "$Installer" init-workspace "$Workspace") || exit 2
check "$Init" status=WORKSPACE_READY || exit 2
Installed=$("$PythonExe" -I -B -S "$Installer" install "$Product" --sha256 "$InnerPin" --workspace "$Workspace") || exit 2
check "$Installed" status=FILES_INSTALLED_NOT_EXECUTED "sha256=$InnerPin" "workspace_relative_path=$Label" || exit 2
Tree=$("$PythonExe" -I -B -S "$Installer" verify-installed "$Product" --sha256 "$InnerPin" --workspace "$Workspace") || exit 2
check "$Tree" status=INSTALLED_TREE_MATCH scope=PINNED_PACKAGE_TREE_AT_CHECK_TIME "sha256=$InnerPin" "workspace_relative_path=$Label" || exit 2
Bundle="$Workspace/$Label"
Doctor=$("$PythonExe" -I -B -S "$Bundle/preview/launch.py" doctor) || exit 2
check "$Doctor" status=INSTALLED_SOURCE_CONSISTENT scope=INSTALLED_SOURCE_RECORD_ONLY || exit 2
```

安装预期为 `FILES_INSTALLED_NOT_EXECUTED`，SHA-256 为 `InnerPin`，相对目录为 `distillflow-personal-cloud@0.91.0`。外部 `verify-installed` 检查精确安装树，只说明核验当时相符；`doctor` 应返回 `INSTALLED_SOURCE_CONSISTENT` 和 `INSTALLED_SOURCE_RECORD_ONLY`，不能替代外置检查。Linux 到此结束；下节入口拒绝 Linux。


### 外部核验返回 HOLD 时

`verify-installed` 失败时仍退出 2，不输出成功结果。在标准错误的 JSON 中，`reason` 保持原义；当前安装器另给固定的 `next_action`，仅供判断下一步：

- `CHECK_ARCHIVE_AND_INDEPENDENT_PIN`：核对归档是否为预期文件，并与另行从可信记录取得的该版本 SHA-256 对照。不要改用下载包自报的摘要。
- `CHECK_SELECTED_WORKSPACE`：核对选中的是原先明确选择并初始化的本地专用工作区，并检查文件是否仍可读。此提示不判定具体是目录、标记、文件属性还是读取条件不符；不要为了通过核验重建标记、改权限或者跟随链接。
- `KEEP_INSTALL_UNCHANGED`：保留现有安装，不启动、不覆盖，也不要手改回执或文件来使检查通过。先确认选中的版本及独立保留的归档，核验不符并不自动要求重装。

未知原因也只建议 `KEEP_INSTALL_UNCHANGED`。旧版安装器可能没有 `next_action`，仍应按 HOLD 处理。这些提示不会执行修复、改变信任依据或批准启动。

## 3. Windows 普通用户：保存首稿、核验、明确留存、只读重开

从核验通过且未改动的安装启动。选择已存在的空的 Windows 本地专用私有目录 `PrivateFolder` 和目录外自己有权处理的结构化任务原文 `TaskFile`，另行保留完整原文摘要 `TaskSHA256`。合格任务可有单独的 `Goal: …`、`Requirement: …`、`Inference: …` 行（所需字面内容放在角色正文内）；不能用冲突或含混任务生成请求。

```powershell
& $PythonExe -I -B -S $Launch guided-first-offline-draft --directory "$PrivateFolder" --task-source "$TaskFile" --task-source-sha256 "$TaskSHA256"
```

如确实同意创建，对 `CONFIRM_CREATE` 输入 `CONFIRM CREATE <当次 challenge>`。完整阅读分角色的 `UNSENT_PREVIEW` 后，若确实愿意保存，对 `CONFIRM_SAVE` 输入 `CONFIRM SAVE <新 challenge>`。只在 `SAVED` 后记录 `project_id` 为 `ProjectId`。没有中间胶囊或第二个任务摘要。任何提示不符或中断都停；`CREATED_NOT_SAVED` 只表示本次建成项目但未留稿。

另行明确选择工作区外三份普通无管理的有限整数数据输入：基线、提案、策略。各自用独立保留的完整文件摘要绑定。输入须符合已安装的纯数据格式，仅支持小整数表达式及有界用例，不执行源文件、不应用提案。

```powershell
& $PythonExe -I -B -S $Launch current-offline-draft-verify --binding-preview --directory "$PrivateFolder" --project-id "$ProjectId" --baseline-sha256 "$BaselineSHA256" --proposal-sha256 "$ProposalSHA256" --policy-sha256 "$PolicySHA256"
```

预览只绑定，不读取这三个文件、不进行算术求值。将本次 `LOCAL_BINDING_PREVIEW` 的 `binding_sha256` 赋给 `BindingSHA256`，再执行一次：

```powershell
& $PythonExe -I -B -S $Launch local-verify-result retain --directory "$PrivateFolder" --project-id "$ProjectId" --expected-binding-sha256 "$BindingSHA256" --baseline "$BaselineFile" --baseline-sha256 "$BaselineSHA256" --proposal "$ProposalFile" --proposal-sha256 "$ProposalSHA256" --policy "$PolicyFile" --policy-sha256 "$PolicySHA256"
```

阅读真实 `LOCAL_CANDIDATE_MATCHED` 或 `LOCAL_CANDIDATE_MISMATCH` 后，若确实愿意留存，对 `CONFIRM_KEEP_LOCAL_VERIFY_RESULT` 输入 `CONFIRM KEEP <本次 challenge>`。等候 `LOCAL_VERIFY_RESULT_KEPT`，退出后再重开；候选匹配退出 0，不匹配退出 3。确认失效、拒绝、占用或不确定时停下，不覆盖、不清理、不重试。原任务和核验材料均不再是重开输入。

```powershell
& $PythonExe -I -B -S $Launch local-verify-result open --directory "$PrivateFolder" --project-id "$ProjectId"
```

`LOCAL_VERIFY_RESULT_OPENED` 返回当前稿与同一完整判定，不重复求值。加 `--original` 切换到原始稿视图，结果仍绑定现有谱系。这是本地一致性，不是独立来源、历史行为或可供旧入口采用的授权回执。不要把私有稿件、结果或确认码贴到共享日志。

工程复核者可用现有 `build_personal_cloud_install_kit.py --output <全新 ZIP> --candidate-commit f093d91864749e90d5b3dc18db8f66a81e12070f --kit-source-commit <外部回执的 kit_source_commit>` 复现。内包候选和套件源码是两个独立固定值；`kit_source_commit` 固定本说明及套件来源，不等于内包提交。不要替换钉、不把复现当成取得旧制品或获准分发。


### 可选：本地只读查看已确认任务意图（Windows）

使用按第 3 节独立记录的当前绑定，不从要验证的文件推回摘要。默认仍只显示状态。只有你明确选择看文本时，才追加 `--include-confirmed-intent`：

```powershell
& $PythonExe -I -B -S $Launch local-verify-result open --directory "$PrivateFolder" --project-id "$ProjectId" --continuation-preview --expected-binding-sha256 "$BindingSHA256" --include-confirmed-intent
```

输出不是完整原稿、授权、独立来源证明或任务完成证明，也没有自动发送。只返回当前保存的 Goal 和 Requirement，按原顺序；已识别的路径、错误或过期绑定应停在 HOLD，不应降级转交数据。勿把输出视为已脱敏或适合分享。
