# DF6-W09-RETAINED-FALLBACK-OUTCOME-033

同一个合成交接会话中，接替结果已经留存、但原写入确认丢失时，能只读核清这次结果并明确告知「已核对，勿重试」。这不是普通成功：仍返回退出 2。正常确认也增加最终权限、期限与现场复核；证据缺失或不一致仍不明，不把「没有结果行」当作「没有执行」。

- [固定候选](https://github.com/eleancorleone-png/DistillFlow/commit/4536d52b449f06d636c1a391604134dad1bce58a) · [四项 CI](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49980284437) · [回执](integration-receipt.json) · [日志摘要](test-logs.md) · [独评与自评](independent-review.md)
- 复用 018 同主体精确读与 028 交接；不再次写入结果，不重发，不新发票，不重开已用目录。020 单路兼容。
- 只验证固定合成的当前活体会话。未验证实际模型、独立保管、跨进程恢复、W04 结算、原机或正式验收。
