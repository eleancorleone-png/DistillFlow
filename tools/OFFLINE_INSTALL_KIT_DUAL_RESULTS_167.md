# DistillFlow 离线候选套件：分别保留原稿和修订稿的核验结果

这是未发布的 165 产品候选，包标签仍为 `distillflow-personal-cloud@0.91.0`，不是旧 0.91.0 内包或正式发布。它使用固定产品提交 `18fbd014da03462ac90aff3066825eeb1208245f`。Windows 普通用户可按以下步骤在私有项目使用；Linux 在此候选仅核验外包、解包和只读核验内包，不支持以下项目、留存或重开步骤。托管候选构建不代表在你的电脑完成验收。没有真实对话接力、模型调用、外部保管、发布或正式验收。

## 1. 独立准备摘要，核验并解开四个文件

在运行任何代码前，取得并核对独立可信的套件回执；其中相互配套的 `OuterPin`、`InnerPin`、`InstallerPin` 都必须与这一套件相符。该候选的内包应为 `5ed603d1c411f0a894ca34ce0e97e9979c1fbacafedb9d528f1bbd2f9840e5b7`，外置安装器应为 `792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32`。本页和包内清单仅用于核对，不能供给可信摘要，也不能证明来源。不要沿用旧套件的外包或内包摘要。

**先从独立可信渠道取得核验说明和 `OuterPin`。不要先解开 ZIP、打开其中的 `INSTALL.md`，或运行来自包内的代码。** 用系统已安装的命令直接核对收到的 ZIP；`Kit` 是该 ZIP 的绝对路径，`OuterPin` 来自独立可信回执：

```powershell
if ((Get-FileHash -LiteralPath $Kit -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant() -cne $OuterPin) { throw 'Offline kit outer digest mismatch' }
```

```sh
actual=$(sha256sum < "$Kit") || exit 2
[ "${actual%% *}" = "$OuterPin" ] || exit 2
```

只有外包摘要完全匹配，才阅读或使用包内说明。以下有界解包命令会再次核对实际读取的同一缓冲区字节，避免把先前比对当成后续读取的保证。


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

Linux 到这里可用系统 Python 运行解包出的 `bundle_installer.py verify`，但仍须使用独立核对过的内包摘要；不要运行后续 Windows 命令：

```sh
python3 -I -B -S "$Staging/bundle_installer.py" verify "$Staging/distillflow-product.zip" --sha256 "$InnerPin"
```

仅预期 `VERIFIED_NOT_INSTALLED`，没有安装或启动。

## 2. 普通 Windows 用户：先安装，再核验安装树

仍使用同一套外部摘要，以普通权限运行 PowerShell。待 `verify-installed` 返回 `INSTALLED_TREE_MATCH` 并显示正确内包摘要及标签，才继续。不相符时保留原状，不启动、不覆盖或改权限。

```powershell
$Installer = Join-Path $Staging 'bundle_installer.py'
$Product = Join-Path $Staging 'distillflow-product.zip'
if ((Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash.ToLowerInvariant() -cne $InstallerPin -or
    (Get-FileHash -LiteralPath $Product -Algorithm SHA256).Hash.ToLowerInvariant() -cne $InnerPin) { throw 'Staged bytes changed' }
New-Item -ItemType Directory -Path $Workspace -ErrorAction Stop | Out-Null
& $PythonExe -I -B -S $Installer init-workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Workspace initialization failed' }
& $PythonExe -I -B -S $Installer install $Product --sha256 $InnerPin --workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Installation failed' }
$Tree = & $PythonExe -I -B -S $Installer verify-installed $Product --sha256 $InnerPin --workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Do not launch installed code' }
$Tree = $Tree | ConvertFrom-Json
$Label = 'distillflow-personal-cloud@0.91.0'
if ($Tree.status -cne 'INSTALLED_TREE_MATCH' -or $Tree.sha256 -cne $InnerPin -or $Tree.workspace_relative_path -cne $Label) { throw 'Unexpected installed tree' }
$Launch = Join-Path (Join-Path $Workspace $Label) 'preview\launch.py'
```

`verify-installed` 是当时的匹配检查，不是永久保证。失败时标准错误可能附有 `next_action`，仅帮助判断该检查归档、目录，还是保留现状；不会自动修复。

## 3. 显式选择私有项目并留存原稿结果

若尚无项目，在已确认的固定安装下选择已存在的空白专用私有目录 `PrivateFolder`，以及目录外的结构化任务文件 `TaskFile` 和独立确认的 `TaskSHA256`。需要创建、保存时，分别按当次提示明确确认；看到 `SAVED` 后记录 `ProjectId`。

```powershell
& $PythonExe -I -B -S $Launch guided-first-offline-draft --directory "$PrivateFolder" --task-source "$TaskFile" --task-source-sha256 "$TaskSHA256"
```

另外明确选择三个项目外的材料文件及各自独立确认的摘要；使用受支持的有限整型纯数据。这里不需要先复制项目绑定。

```powershell
& $PythonExe -I -B -S $Launch local-verify-result retain-current --directory "$PrivateFolder" --project-id "$ProjectId" --baseline "$BaselineFile" --baseline-sha256 "$BaselineSHA256" --proposal "$ProposalFile" --proposal-sha256 "$ProposalSHA256" --policy "$PolicyFile" --policy-sha256 "$PolicySHA256"
```

只对明确要保存的原稿核验结果，在看完裁决后回复一次 `CONFIRM KEEP <challenge>`；用当次提示给出的原始摘要替换占位符，不加第二个前缀。只有明确输出 `LOCAL_VERIFY_RESULT_KEPT` 才说明已留存。在当次裁决中独立记录 `binding_sha256` 为 `OriginalBindingSHA256`。退出码 3 可以是已确定的候选不匹配；只有同时看到相应的明确留存回执才算保存。未知效果不得盲目重试。

## 4. 比较修订并另行确认，只留下一份修订

选定同一项目、已有原稿绑定、修订原文 `RevisedFile` 和独立确认的 `RevisedSHA256`。比较只读，但可显示任务差异；在私有本地终端查看。看完后独立记录比较回执的 `review_sha256` 为 `ReviewSHA256`。

```powershell
& $PythonExe -I -B -S $Launch local-verify-result review-retained-original --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256" --revised-source "$RevisedFile" --revised-source-sha256 "$RevisedSHA256"
```

先读比较内容；只有确认要保留这个确切修订，才运行下一个命令：

```powershell
& $PythonExe -I -B -S $Launch local-verify-result revise-retained-original --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256" --revised-source "$RevisedFile" --revised-source-sha256 "$RevisedSHA256" --review-sha256 "$ReviewSHA256"
```

后一个命令要求新确认时，只输入 JSON 提示中 `challenge` 字段的完整值，一次即可；不要输入引号或整行 JSON。该值已经带有 `CONFIRM REVISION ` 前缀，不要再加一次。只在收到 `LOCAL_DRAFT_REVISION_RETAINED` 时确认这份修订已保存。旧原稿及留存结果不改动；原稿的结论不会自动变成修订稿的验证结果。

## 5. 分开核验和留存修订稿的结果

明确核对原稿绑定与同一个已评审修订的 `ReviewSHA256`；为修订结果选择并独立核对三份项目外材料。下方 `RevBaselineFile`、`RevProposalFile`、`RevPolicyFile` 是这次明确选择的文件，不从旧结果自动继承。

```powershell
& $PythonExe -I -B -S $Launch local-verify-result retain-reviewed-revision --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256" --expected-review-sha256 "$ReviewSHA256" --baseline "$RevBaselineFile" --baseline-sha256 "$RevBaselineSHA256" --proposal "$RevProposalFile" --proposal-sha256 "$RevProposalSHA256" --policy "$RevPolicyFile" --policy-sha256 "$RevPolicySHA256"
```

读完新的修订裁决，在明确愿意保存时输入当次新的 `CONFIRM KEEP <challenge>` 一次；不要复用原稿或修订确认。只有明确输出 `LOCAL_REVIEWED_REVISION_RESULT_KEPT` 才表示保存成功。退出码 3 可能是结果不匹配；同样以明确的留存回执为准，不盲目重试。原结果不会被覆盖，已有修订结果也不会再写一份。在这次裁决中独立记录 `binding_sha256` 为 `RevisedBindingSHA256`。

## 6. 用三个已记录的值只读重开状态

此前的解析原文和三份评价材料可以不再在原位置。不要从现在要核验的结果文件里重新造摘要；用先前独立记录的原稿绑定、修订评审摘要和修订结果绑定。

```powershell
& $PythonExe -I -B -S $Launch local-verify-result open-reviewed-revision-result --directory "$PrivateFolder" --project-id "$ProjectId" --expected-original-binding-sha256 "$OriginalBindingSHA256" --expected-review-sha256 "$ReviewSHA256" --expected-revised-binding-sha256 "$RevisedBindingSHA256"
```

匹配时只输出固定状态 `LOCAL_RETAINED_REVISION_STATUS_ONLY`：当前是修订稿、未发送、原结果仍属原稿、修订绑定匹配，任务完成情况未知。不输出草稿、结果正文、项目标识或摘要。不匹配或使用旧的普通 `open` 处理这个双结果布局，会拒绝且不输出正文。这个操作不会重算、写入、发送或自动继续任务。
