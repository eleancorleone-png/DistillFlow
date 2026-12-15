# R30 · FILE 个人版契约重构与正常执行

**`PERSONAL_CONTRACT_REVISED_AND_IMPLEMENTED`。个人版 P.delivery（本地普通文件保管及取回）在原机隔离范围通过独立验证。原 FILE/Q03 事件丢失计量未关闭。**

- [新契约 DF.W07.FILE.PERSONAL.LOCAL-CUSTODY/1.0](./personal-file-contract-v1.md)：不再要求为确定性本地保管部署 TPM 或独立云锚。仍要求合法新任务、事前持久预约、完整对象摘要和长度、同事务写入字节和收据、可独立重取、未知不自动重发。
- [实际源码](../../model-tools/w07-file-personal-r30/file_personal_r30.py)是新版 Windows CLI，原机经 Python 编译检查并实跑 Win32 句柄和本地 SQLite。不是改名的 R29 只读工具，也没有覆盖旧 R27 链。完整流程见[运行说明](./execution-guide.md)。
- **19/19 原机专项**（最终固定源码）覆盖合法正向、5 进程竞争只发生一次源尝试/打开/读取、提交前和提交后无回执的真实进程终止、溢出事务、损坏、只读取回和历史拒绝。冷审直接取回 258,312 字节且两次完全相同；源已移除。首验短名失败会残留空库，前置验证父目录后同场景拒绝且零残留；首败未删除。新增验证与历史 31+24+3 分开。
- **未测量就不报数字。** JSON 明示 `measurement_qualified=false`、`coverage=UNKNOWN`、`LogBuffersLost=null`。仍开放旧停止/同次计量及独立域正式资格，旧 26 项、正式验收新增关闭均为 **0**。未部署生产。
- **保留实际反证。** 独立原机将成功合成任务的同一库原地写回一份内部一致的早期状态后，原任务可以再次读取并生成不同 nonce/回执，虽然内容相同。故只能保证持续保持最新的可信本地存储；不是防全域/库回滚、对抗管理员或活内存恢复。已知还原只读，不允许继续重试。

[新旧映射](./contract-mapping.json) · [首败与最终记录](./validation-receipt.json) · [独立冷评](./independent-review.json) · [R29](../DF6-W07-TRUSTED-ANCHOR-IMPLEMENTATION-AND-CONVERGENCE-029/README.md)
