# DistillFlow W07 · 原机复现交接 R1

本包面向 Windows 原机，先验证交接，再按顺序做实测。没有连接原机、没有启动候选或改变授权。不要把云端 PASS 当作原机 PASS，也不要用合成材料补原机原件。

## 第一阶段：默认只读，不要管理员窗口

1. 将 ZIP 解压到一个新的本地目录，不覆盖 DistillFlow 工作区。没有外部依赖，也不需要网络和原始路径。
2. 在解压目录打开 PowerShell，按现有脚本策略运行 `./Verify-Workpack.ps1`；或已有 Python 时运行 `py -3 -IB Verify-Workpack.py`。**预期 PACKAGE_BYTES_MATCH**。否则停止。若 PowerShell 策略拒绝，不修改策略；用已安装的 Python，或仅保留拒绝信息。
3. 用已安装的 Python 做归档预检（不用安装库）：

   `py -3 -IB .\snapshot\personal\w07-cloud-q01-q04-r1\w07-personal-preflight-r1\preflight.py .\snapshot`

   预期 14 个固定输入均匹配，显示 5 个 HOLD 行（Q03 FILE、RT 分开）。退出 0 只代表归档一致；没有启动授权。
4. 等 Owner 明确恢复原机任务后，再按 `operator/` 中的卡片核对确切登记对象。先做 Q01/Q04 只读登记和 Q02 只读能力，再做 Q03 计划比较；缺一项就报告该门槛，不查其他本机目录或系统日志。

## 第二阶段：逐项批准后的实测复现

见 `operator/CONTROLLED-REPRO.md`。里面明确区分两类：**可在原机再跑的已验证合成组件**，以及**目前缺少准入条件、不能直接跑的真实候选**。不要把二者混起来。窗口顺序：所有读查询先做，Q02 如后续获准采集、Q03 FILE 和 RT 分开且互斥；Q04 不自动启动。任一未知副作用先对账，绝不重试旧尝试。

## 留下什么

每个新操作记录原机作用域、源/构建摘要、唯一新尝试 ID、返回码、STOP/关闭/清理证据，以及无法取得的原件。正式原始材料从现有私有渠道保管；只在 GitHub 留公开安全回执，不放本机 SID、路径、密钥、未脱敏 ETL 或真实任务。证据目录不清理到回读成功；仅清理新建、明确归属的试验目录/对象及临时授权，不删除原机历史。

归档基准：`7f6aad7ef06b73b7e45fb3bf6e884a896635d145`。`snapshot/` 保留公开文件原字节与仓库相对路径；`cloud-proof/` 记录工作包本身的复验（如存在）。

## 四线操作卡

- [Q01 只读核对](operator/q01/OPERATOR.md)
- [Q02 原机只读能力采样](snapshot/personal/w07-cloud-q01-q04-r1/q02-owner-handoff-r1/README.md)
- Q03 [FILE 操作卡](snapshot/personal/w07-cloud-q01-q04-r1/q03-return-cards-r1/FILE-CARD.md) / [RT 操作卡](snapshot/personal/w07-cloud-q01-q04-r1/q03-return-cards-r1/RT-CARD.md)，不能拼接或并行。
- [Q04 原机登记核对](operator/q04/README.md)

归档原件的字节不要用编辑器重新保存。Q01 操作卡里“快照根目录”是解压后的 `snapshot/`（不是 ZIP 外层目录）。如系统没有 `python` 命令但已有 Python Launcher，可把命令里的 `python` 换成 `py -3`；建议 Python 3.10+。Q03 包内 C++ 源是仓库原始 LF 字节；云端构建包装器曾以 CRLF 写出，两个摘要口径不同。按各自口径比对，保留原始文件，不为了“匹配”改写归档。
