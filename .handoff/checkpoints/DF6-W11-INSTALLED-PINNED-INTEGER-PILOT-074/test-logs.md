# 074 固定测试证据

[最终运行 50364098874](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50364098874) 五绿。0.64.0 / 87 文件 / 1,020,327 B / SHA-256 `efa0bfaaf6f9cc9d5ffd2952eea71bf7ad4cae420483c700c95109835bbdd1e2`。Windows 730 通过，Linux 577 通过、153 平台跳过。

- Windows 155376309732 普通用户 Firefox：实际两臂同序输入 -2、3，原件 -4、6，隔离候选 -6、9，与预置策略一致的结果为 0/2→2/2。缺失、互换与旧确认均拒绝；原件不变，使用新进程以原摘要实际只读核验。受控实验真实写入后退出 74，记录 APPLYING；新进程报告 HOLD，所谓恢复只给 HOLD_NO_REPLAY，不发生修复写入及重跑。受控中断不等同 Firefox 端现场事故或生产安全证明。
- Linux 非 root 155373528807 保留该 Windows 模式拒绝，不声称 Linux 运行试点。旧固定 035 同仓中继 155386926500 仍为原 1799 B，无新传输；旧 HALF 验证路径保留。
- [首次 50360467701](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50360467701) 拒绝见证和进程清理竞争，Windows 红，旧下游未跑；修订仍要求真实拒绝、无写入及监听关闭，仅等待自然拒绝退出，对尚存活的拒绝会话明确停止。没有修改产品权限或测试通过标准。
