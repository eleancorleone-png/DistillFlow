# 受控实测入口（不自动启动）

**先做 START-HERE 第一阶段。原机实测须 Owner 明确恢复，并明确批准本次范围。** 未验证工具、身份、目录或授权时停止，不安装、不改管理员配置、不降低执行策略。

- Q01：`snapshot/personal/w07-cloud-q01-q04-r1/q01-terminal-store-r1/windows-probe.py` 是已通过云端的 **合成文件组件**，需要 Windows x64 和 Python 3.12+。仅在新、空、目录名以 `df-q01-obj-` 开头的临时目录运行；复制该脚本及被冻结的 `snapshot/.handoff/model-tools/q01-terminal-intake-r1/terminal_intake.py` 到目录，在该目录用 `py -3 -IB windows-probe.py`。预期 `DF_Q01_OBJECT_INNER`、116 字节、两对硬链接，重复创建拒绝、同摘要异对象拒绝。勿用真实原件，勿执行传输；真实后端 5 个 sealed 入口仍需已登记、受保护实现。终态未知只读对账。
- Q02：使用本包只读能力入口（见 Q02 卡），无 ETW 或 TDH 采集。即使 8 个出口都具备也不能自行为内核来源或 ETL 解码输入放行。原机真实 Q02 缺来源隔离和持有对象证据时停止。
- Q03：`snapshot/personal/w07-cloud-q01-q04-r1/q03-file-across-stop-cloud-r2/probe.cpp` 与 `q03-rt-terminal-observer-cloud-r1/{probe.cpp,monitor.py}` 是云端已实跑的 **自有单标记组件**。必须选一条，使用已安装 MSVC/Windows SDK x64，并先由协调人确认当前无冲突会话和明确的单次范围。FILE 使用新的固定工作目录和其中唯一 `trace/q03.etl`，只运行一次；RT 仅一条自有用户态事件，监护脚本负责固定控制器与观察进程。构建与执行参数以 Q03 卡中的固定工作流为准；原机禁止启用云端工作流本身，禁止内核采集、全局提供者、正损失加压以及两个 Q03 lane 并发。组件通过也不是原要求的正向丢失验收；零丢失必须照实记录。
- Q04：先用只读 intake 核对既有授权、K/W 主体、同对象只读租约和私有原件目的地。14 项历史配置仍为空；5 个真端口未接。不要在原机拿云端账户或合成 pin 登记，不新增账户，不改 ACL，不重启服务，不发密钥；实际启用需单独明确授权，不随本 ZIP 执行。云端 E/K/W 与 ACL 实测回执只作证据对照。

## Q03 合成探针的明确构建参数

只在 Owner 已单独批准本次原机 **单会话、单标记** 后，由协调者在空白临时目录按选定的一行执行。先记录 `cl` 和 SDK 的实际版本；仅用已安装的 x64 Native Tools，不安装工具、不改策略。FILE 和 RT **各用不同的新目录，一次只做一个**。不把普通权限失败当作提权理由。

| 选线 | 从包内复制到本次空目录 | 在 x64 Native Tools 中构建 |
|---|---|---|
| FILE | `q03-file-across-stop-cloud-r2/probe.cpp` | `cl /nologo /W4 /EHsc /std:c++17 /DUNICODE /D_UNICODE probe.cpp /link advapi32.lib ole32.lib bcrypt.lib` |
| RT | `q03-rt-terminal-observer-cloud-r1/probe.cpp`、`monitor.py` | `cl /nologo /W4 /EHsc /std:c++17 /DUNICODE /D_UNICODE probe.cpp /link advapi32.lib ole32.lib` |

编译退出非 0 就停止；否则保存 `Get-FileHash -LiteralPath .\probe.exe -Algorithm SHA256` 结果。以下运行命令只能选一个：

- FILE：在同一临时目录创建空的 `trace` 子目录。一次运行 `py -3 -IB -c "import pathlib,subprocess; raise SystemExit(subprocess.run([str(pathlib.Path('probe.exe').resolve()),str(pathlib.Path('trace/q03.etl').resolve())],stdin=subprocess.DEVNULL,timeout=25).returncode)"`。预期看到单次 FLUSH、STOP、原柄重开和两次 EOF；保留原始字段。
- RT：在对应临时目录运行一次 `py -3 -IB monitor.py`。脚本有时限，仅查自己创建的控制器、消费线程及观察进程。预期原始 QUERY/STOP、终止观察和原始 QPC；规则差异及零丢失照实记录。

退出非 0、超时、没有 STOP/归属不明：停止并保留原始私有日志，不重跑，不按名称停止其他会话。仅在确认本次状态和回读、获得对应清理授权后处理本次临时目录。两个命令都只是已通过的云端**合成组件**的原机复现，不包含真实正向丢失测试或验收放行。
