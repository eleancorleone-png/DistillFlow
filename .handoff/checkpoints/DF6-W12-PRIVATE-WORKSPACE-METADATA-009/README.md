# W12 首个私有状态投影 · 009

固定候选 [`177d5eaa34fcbb80b034f844dce7d40a34ba036e`](https://github.com/eleancorleone-png/DistillFlow/commit/177d5eaa34fcbb80b034f844dce7d40a34ba036e)、0.8.0；同一份包 SHA-256 `6c20a4caa98dedeb3c9507cacb12ee9ac16f641d2ef258b72d2e5eb5eeb92720`。Windows 真实普通用户和 Linux 非 root 从实际安装产品测试。Windows **486/486**，Linux **342 通过、144 平台跳过**。[四项实际 Actions](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49931313076)。

`workspace.read_workspace_summary` 复用原 [W02 State](https://github.com/eleancorleone-png/DistillFlow/blob/7724af41028cf91f206d647630dbe995300fec37/distillflow/state.py)。只返回当前 revision，或附带一条精确的「本人命令是否有记录」布尔值。选定命令时，数据库用一条参数化的同项目同主体 EXISTS；外部看到的不是命令或正文。源码原 State 只增加一处窄方法。测试覆盖 revision 0→2、本人为 true、其他主体同名和不存在均 false、撤权/跨项目/受限副本拒绝，且 SQLite 检查只允许元数据列，并核对数据库状态不变。保留合成拒绝审计，但不回显。

这不是工作台界面、真实操作系统隔离或执行认证。拥有记录不表示命令已执行或通过；没有证明侧信道、整个进程/网络、U/E 或任何正式关口。未触碰原机、真实数据/模型或新增付费。已继承 RT、W08/W09/W10/W11 的旧验证。

[机器回执](integration-receipt.json) · [测试证据](test-logs.md) · [独立复审](independent-review.md) · [下轮提示词](next-execution-prompt.md)
