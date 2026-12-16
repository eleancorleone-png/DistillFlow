# DistillFlow Cloud Preview

这个包只做一件事：用已批准的本地 FILE 快照生成离线请求预览。它不调用模型、不需要 API 密钥、不应用补丁，也不运行预览内容。它不是 V1 成品或 W07 验收结果。

## 1. 验证并安装文件

使用原有的 `bundle_installer.py` 和从可信发布记录另行取得的归档 SHA-256。不要用下载包内自报的哈希作校验依据。以下是 Windows PowerShell 示例，先将变量指向实际文件和已存在的专用普通目录；工作区初始化和安装须以普通用户而非管理员运行。

```powershell
py -3 -I -B -S $Installer verify $Archive --sha256 $ArchiveSha256
py -3 -I -B -S $Installer init-workspace $Workspace
py -3 -I -B -S $Installer install $Archive --sha256 $ArchiveSha256 --workspace $Workspace
```

确认安装回执为 `FILES_INSTALLED_NOT_EXECUTED`，将 `$Bundle` 指向工作区内回执字段 `workspace_relative_path` 指定的目录。安装只发布文件，不自动执行。

## 2. 生成离线预览

需要 Windows 本地固定磁盘、Python 3.11 或更新版本、可信的 R36 规格 JSON（引用已存在的 R31 FILE 快照及 R32 目录），以及另行保留的目录清单 SHA-256。它与第 1 步的包归档哈希不是同一个值。输入和输出都用绝对 `.json` 路径，输出文件必须尚不存在，且父目录已存在。

```powershell
py -3 -I -B -S "$Bundle\preview\launch.py" preview --spec $Spec --manifest-sha256 $CatalogSha256 --out $Out
```

成功时，终端输出 `PREVIEW`、请求 SHA-256 和预览文件 SHA-256。预览文件可能含源代码和任务内容，请保存在私有位置，不要直接上传或提交。清单哈希不符会返回 `HOLD`，且不会创建预览文件。遇到拒绝先核查可信输入，不要把猜测得到的哈希当作授权。

开发和回归使用云端环境。云端 Windows 的 staged smoke 验证的是已物化包的原生 FILE 离线预览，并不证明普通用户安装成功或在原机完成验收。原机只用于最终成品的落地测试，不是开发或提示词生成的前置条件。
