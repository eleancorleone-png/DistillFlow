# DF6-W11-INSTALLED-ISOLATED-VERDICT-027

实际修正固定公开 `half` 隔离事务的错误成功判定面。旧版已有两臂源码与策略摘要校验，新版用既有冻结策略逐项核实际观测、顺序与类型，不再仅看回执的通过标签和总数。017 仍严格核验旧结果建议，两处分辨逻辑共用，没有新增测试执行器。

- [产品固定提交](https://github.com/eleancorleone-png/DistillFlow/commit/6dbb494c2019ccf752206db4f9fe1513f22ff6f8) · [工程回执](integration-receipt.json) · [验证日志](test-logs.md) · [独立评价](independent-review.md)
- Windows 普通账户：真实受限执行仍是 [2,2] 的 1/2 到 [2,3] 的 2/2；首次矛盾保守 HOLD，仅在已批准的隔离副本内处理；10 类不可核验 VERIFIED 留存结果在三入口均只读拒绝，未重跑，不改原件。
- 说明精度：新版逐项复核专指拟认定或读取的 VERIFIED。已合法补偿的 HOLD/restored=true、RESTORED 仍沿旧独立分支回查已有状态和文件，不适用“尚未恢复”的描述。对不一致 VERIFIED 的只读 HOLD 不表示恢复或重测。
- Linux 非 root 同包验证，只跑可移植的结果判定，不运行 Windows 隔离事务。无真实独立来源、系统进程遥测、W11/阶段七正式验收、原机或发布。
