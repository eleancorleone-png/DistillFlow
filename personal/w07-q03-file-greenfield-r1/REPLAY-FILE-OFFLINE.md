# Q03 FILE · 原机离线复现

在已授权的普通账户、**干净的固定提交检出**中，从本目录执行一次：

```powershell
python -B -I -S .\replay_file_offline.py
```

- Windows x64，现有受信任的 CPython x64 3.10+（标准库含 SQLite，未启用优化）、PowerShell x64 7.3+（`pwsh` 在 PATH 中）；无需管理员、网络或安装服务。不要使用系统应用商店的 Python 占位符。
- 使用已有的可写本地临时目录。R1 仅接受非重解析、盘符开头的 ASCII 路径，目录名限定为字母、数字、下划线、点、空格、短横线。不要为运行脚本调整 ACL 或执行策略。
- 输入仅限同提交清单钉住的源码（CRLF 按 LF 比较）；启动器将校验过的字节放进一次性目录，复用现有合成事务、临时普通文件和独立日志。**不调用生产 writer，不启用 ETW，不读取历史 ETL，不打开任何实际槽。**
- 预期退出码 0 且标准输出最后一行是 JSON：`scope=synthetic_only`、`platform=win32`、`acceptance=false`，终态和外层租约测试全部通过，普通文件交接 `read_only=true`、`same_object=true`、`observer_enrolled=false`。不把两个同账户进程当作独立信任域。完整标准输出及退出码留在现有私有 AEM；不要公开未经脱敏的错误输出。
- 失败时保留错误及首个失败步骤，不重试、不切槽。启动器正常结束或异常退出会尝试清除本次临时目录；若被强行中止，先核实没有子进程残留，再只清理本次创建的 `DF-W07-Offline-*` 目录。无系统设置或生产数据需要回滚。
- 云端回归：`python3 -B -I -S replay_file_offline.py --linux-fixtures`。只切换到既有 Linux 测试路径；无 Windows 句柄交接项，不能据此推断 Win32 结果。没有执行授权或证据缺口的自动补齐功能。
