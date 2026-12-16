# 012：无关文件损坏不再把 W09 交接状态卡住

候选 [`53ec7082e29f145778b97f8f2d0a5e85074c2227`](https://github.com/eleancorleone-png/DistillFlow/commit/53ec7082e29f145778b97f8f2d0a5e85074c2227)，0.10.0，双平台同包 SHA-256 `92a6368b0aa7d0d4c0b502eecb068e90f3fe339ead48b4c71a8c673b4070f138`。Windows 普通用户、Linux 非 root 实际安装，在同一受控夹具上用固定旧 W09 Git blob 对照：同项目里一份无关资产损坏，旧 `status` 报 `artifact_corrupt`，新 `status` 仍返回 `SUSPENDED`。新路径一次读取准确交接记录、一次验证原来绑定的源；无观察到的求值或持久变更。故意损坏真正绑定的源、撤权、错项目/摘要仍拒绝；claim 无 result 保持 `HOLD_NO_REPLAY`。

全库审计前后仍检出损坏，没有为通过而弱化检查。对照执行固定旧模块与当前原样保留的旧 W02 广读函数，不是另一份完整历史安装或正式等效。旧源确为固定 010 提交的原始 blob，无用户数据、原机、费用或正式状态变更。011 外层工具仍保留；它固定的 010 内包不是本轮 0.10.0，不能互换摘要。

[四项实际 CI](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49934175229)：Windows 493 通过；Linux 349 通过、144 跳过。 [机器回执](integration-receipt.json) · [红绿证据](test-logs.md) · [A/C 独立复审](independent-review.md) · [下轮提示词](next-execution-prompt.md)
