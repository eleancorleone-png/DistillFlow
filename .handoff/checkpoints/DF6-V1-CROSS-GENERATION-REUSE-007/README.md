# V1 统一候选 007 · 复用早期实现做交接和证据核对

固定候选 [`b044e5249de51735e91ae77b931add7cafefcfdc`](https://github.com/eleancorleone-png/DistillFlow/commit/b044e5249de51735e91ae77b931add7cafefcfdc)，0.6.0 归档 SHA-256 `a4c01adf47dc1331f0521ed40cc05b4c5ccd553d984ad941266cd0e2ccdc1b0a`，两平台同一包真正安装并运行。Windows 475/475，Linux 331 通过、144 个平台特定跳过。初版失败、独立冷审与整改留档，不虚报首次通过。

1. W08 完成 006 同项目合成撤销跨重启，并在本包复跑：当前有效发布可重新派生；旧归档遇外置 REVOKED 或已留存 UNKNOWN 即拒绝新旧引用。外置权威串行写与独立回读是前提，不证明 keeper-side CAS、并发写、全域回滚或生产持久化。
2. W09 复用 W02/W06/W05/W01，装机后从精确来源做单项目合成交接、重开状态且不重复求值。保留撞到同一持久 claim 的两合成竞争者只执行一次的回归，不宣称两真实域或多进程环境的生产保证。
3. W11 复用早期 W04 和 W07 读证对账，只读核对同次合成发送；串次/错摘要/缺证不通过，封存材料不改，物理计量为空。不是外部来源、真正独立授权、数据公共性、真实模型或正式资格证明。
4. W10 L0、W12 读视图、W13 观察及 W14 持续集成仍按 G/P2 最小依赖推进；没有开启外部研究、真实工作台或生产反馈。W07 剩余真实缺口保持原延迟闭合和资格状态，不重跑已经通过的 R58。

AEM 复用原生 002 工具。006 常规归档 push 自动触发 [run 49929379827](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49929379827)，Runner 无写权限，归档者发布三份派生文件并回读，派生提交 `54c1dd85` 未产生同名运行。007 使用同一条链；不声称绕开归档流程的外部 push 能无人兜底发布。R54 原机等待字段保留历史，不再是活跃导航。

[实际复用表](reuse-map.md) · [测试及失败](test-logs.md) · [机器结果](integration-receipt.json) · [独立复审](independent-review.md) · [下轮提示词](next-execution-prompt.md)
