# DistillFlow 个人版云端候选：本地快照与离线预览

这个候选包可以对一份经明确批准的本地 FILE 源文件生成离线请求预览。不配置密钥，不调用模型，不发送请求，不应用补丁，也不执行预览中的内容。它不是已验收的 V1 成品或 W07 完成证明。

## 1. 验证并安装

用原有的 `bundle_installer.py` 和从可信发布记录另行取得的归档 SHA-256。不要把下载包中自报的哈希作为信任依据。以下 PowerShell 示例须以普通用户运行。先将变量指向实际文件和你控制的专用本地目录。安装器不覆盖旧安装；若工作区里已有同名同版本目录，请为这次验证选择新的专用工作区。

```powershell
py -3 -I -B -S $Installer verify $Archive --sha256 $ArchiveSha256
py -3 -I -B -S $Installer init-workspace $Workspace
py -3 -I -B -S $Installer install $Archive --sha256 $ArchiveSha256 --workspace $Workspace
```

确认回执为 `FILES_INSTALLED_NOT_EXECUTED`，将 `$Bundle` 指向工作区内回执字段 `workspace_relative_path` 指定的目录。安装只写入文件，不自动执行。Linux 可独立验证与安装归档；这里的原生 FILE 命令需要 Windows 本地固定磁盘和 Python 3.11 或更新版本。

## 2. 明确批准一份快照

在私有、非共享目录内选一份你有权读取的文件。云端回归只用合成文件，例如包含 `demo_function` 的短脚本。确认输入字节、项目标识、符号名和任务说明；将 `$Work` 指向私有目录下尚未使用的绝对路径，绝不要复用旧工作目录。任务说明不要写入凭证或其它秘密。

```powershell
$Source = (Get-Item -LiteralPath $Source).FullName
$SourceLength = (Get-Item -LiteralPath $Source).Length
$SourceSha256 = (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant()

py -3 -I -B -S "$Bundle\preview\launch.py" prepare `
  --source $Source --sha256 $SourceSha256 --length $SourceLength `
  --project demo_project --symbol demo_function --task '为 demo_function 生成离线请求预览' `
  --work $Work --approve-local-snapshot
```

`--approve-local-snapshot` 只同意此路径、字节数和 SHA-256 对应的本地快照，不授权发送内容。成功时，输出 `PREPARED`，以及绝对 `spec` 路径和 `manifest_sha256`。在工作目录之外保留这组输出。清单哈希用于检验一致性，不代表另行取得的独立授权；不要根据未经核实的文件重算哈希来代替它。若返回 `REJECTED`，先检查输入与批准是否仍一致。若返回 `HOLD`，这次本地写入可能未完整完成；检查并隔离该工作目录，不要照用其中的规格或原地重试。

## 3. 从该快照生成离线预览

用上一步返回的 `spec` 和 `manifest_sha256` 设置 `$Spec`、`$CatalogSha256`。目录清单哈希不同于归档 SHA-256，也不同于源文件 SHA-256。`$Out` 必须是尚不存在的绝对 `.json` 路径，其父目录应已存在并由你独占使用。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" preview --spec $Spec --manifest-sha256 $CatalogSha256 --out $Out
```

成功时输出 `PREVIEW`、请求 SHA-256 和预览文件 SHA-256。预览和快照可以包含源代码和任务文字：留在私有位置，不上传、不提交到 GitHub，也不要粘贴到测试日志。清单哈希不符时不会生成预览。若已有可信 R36 规格、R31 FILE 快照、R32 目录和独立保留的目录清单哈希，可直接使用原 `preview` 命令。

候选的源码和归档可追溯到单一固定 Git 提交；包内源码一致性检查不能取代从可信发布记录校验外部归档 SHA-256。GitHub Actions Windows/Linux Runner 用于开发和中间验证；最终成品落地测试才使用原机，原机不是开发、提示词生成或云端回归的前置条件。
