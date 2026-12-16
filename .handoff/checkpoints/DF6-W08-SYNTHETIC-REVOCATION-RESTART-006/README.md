# W08 合成撤销跨重启 · 006 已核验

固定产品 `609c6d6406e43bc214b04f6821d941156b1e3477`，包 0.5.0，SHA-256 `0a5dcd34d29071361f3b26bffbf6a7b55a2dafdf16eff7a2e8a6a15b878399ea`。双平台相同包实际安装：Windows 普通用户，Linux 非 root。Windows 464/464，Linux 320 通过、144 平台跳过。发布后新进程能重新派生并读到绑定的当前合成材料，随后回放**相同**撤销前归档；旧引用和重新派生的四类标签均拒绝。另核对缺/错权威、错目的/主体、epoch 漂移以及保管器已留存 UNKNOWN 而确认丢失。此处读的是固定 W02 归档支持的同项目只读预览，不是实时 SQLite 或真实共享内容。

复用早期 W02 `State.backup_project`、`recovery.preview_backup`、`FixtureAuthority`（[初始固定资产](https://github.com/eleancorleone-png/DistillFlow/commit/2aae970c88aa43d1df653789144b64d5cc2125ca)）。无通用持久层，无新增恢复或授权系统。保管者必须单一串行写且权威读回；不是跨进程 CAS。明确未开始外部写入时，外部 ACTIVE 仍在、当前进程已封锁；只有独立保管实际进入 UNKNOWN 才能证明随后拒绝。无同域全回滚或正式资格。四类引用只是一个守卫的策略标签。

[四项云端作业](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49928449512) · [机器结果](integration-receipt.json) · [定向用例](test-logs.md) · [冷复审](independent-review.md)。当前 07:09 Owner 的实际 W09/W11 后续任务已并行，不依赖本项闭合。
