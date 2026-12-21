# DistillFlow 离线候选套件：引导保存本地核验结果

这是未发布的 159 产品候选，包标签仍为 `distillflow-personal-cloud@0.91.0`，不是旧 0.91.0 内包或正式发布。它使用固定产品提交 `3650d39bcc03ea83a9cf5e76a0f655c6d1a627ab`。Windows 普通用户可走完整操作；下列引导保存流程不支持 Linux。只用用户明确选择的私有项目和材料，不会发送内容或调用模型。

## 1. 独立准备摘要，核验并解开四个文件

在运行任何代码前，取得并核对独立可信的套件回执；其中相互配套的 `OuterPin`、`InnerPin`、`InstallerPin` 都必须与这一套件相符。该候选的内包应为 `2f3caa3baccdfa53dc0bf386f3e41b0b63f75265b97e45053dae34daa4ab3309`，外置安装器应为 `792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32`。本页和包内清单仅用于核对，不能供给可信摘要，也不能证明来源。不要沿用旧套件的外包或内包摘要。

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

## 3. 选择项目、核验材料，并确认留存一次

对已有的可用私有项目，选定其原专用目录及记录的 `ProjectId`。若需要新建项目，选择一个已经存在的空白 Windows 本地专用私有目录 `PrivateFolder`（不在安装树或输入文件目录内），和目录外的结构化任务 `TaskFile` 及其独立摘要。任务可用 `Goal:`、`Requirement:` 写明目标与约束。

```powershell
& $PythonExe -I -B -S $Launch guided-first-offline-draft --directory "$PrivateFolder" --task-source "$TaskFile" --task-source-sha256 "$TaskSHA256"
```

只有明确同意时，按各自当次提示输入 `CONFIRM CREATE <challenge>` 和 `CONFIRM SAVE <challenge>`。保存后记录 `ProjectId`。之后另行选定三个普通文件：基线、提案和策略，以及各自独立取得的完整 SHA-256。它们须位于项目外，使用此版本支持的有界整型纯数据格式。该命令不会运行源代码或应用提案。

```powershell
& $PythonExe -I -B -S $Launch local-verify-result retain-current --directory "$PrivateFolder" --project-id "$ProjectId" --baseline "$BaselineFile" --baseline-sha256 "$BaselineSHA256" --proposal "$ProposalFile" --proposal-sha256 "$ProposalSHA256" --policy "$PolicyFile" --policy-sha256 "$PolicySHA256"
```

这一步不要求先复制项目绑定。先读完整核验结果，再决定是否在 60 秒内输入该轮的 `CONFIRM KEEP <challenge>`。只确认一次；不输入、输入不同、材料或草稿变化，均不会留存。只有看到 `LOCAL_VERIFY_RESULT_KEPT` 才算留存成功；如结果不明，不重发确认、不覆盖已有结果。若以后可能需要仅看状态，在这次核验结果中记下 `binding_sha256`，并保留在本地。

## 4. 稍后明确打开，不会自动继续或重算

只想核对当前保留结果的状态时，用此前独立记录的绑定摘要。不要从现在要核验的结果重新造一个摘要：

```powershell
& $PythonExe -I -B -S $Launch local-verify-result open --directory "$PrivateFolder" --project-id "$ProjectId" --resume-status --expected-binding-sha256 "$BindingSHA256"
```

状态检查只显示固定的匹配、未发送、任务完成情况未知；不显示正文、标识或摘要。不匹配即停止。若明确要阅读完整草稿与结果，才在私有本地终端用普通 `open`；可加 `--original` 查看原稿。这种完整打开会输出私有内容，但也是只读，不重算或自动继续任务。
