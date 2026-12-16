# 013 · 离线预览重复字段固定拒绝

候选 [`91c3b1017f9256b9198d5dd51dc6a945819394e7`](https://github.com/eleancorleone-png/DistillFlow/commit/91c3b1017f9256b9198d5dd51dc6a945819394e7)，包 0.11.0 SHA-256 `13dbf380ea5047b53267f53aaef1292212d8ad6993d711c81545ef9134975dec`。[四项云端作业](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49935491467)全通过。Windows 500/500，Linux 356 通过、144 平台跳过。Windows 实际普通用户安装并验证正常 split/equals/direct；六类重复字段组合按固定错误拒绝，未启动子操作、未创建/覆盖输出、不回显、数据不变。Linux 安装和适用回归不冒称原生 FILE 预览。

旧 launcher/direct 以固定 Git 源码和成对无副作用哨兵运行，旧版选择最后一项，新版提前拒绝。未执行旧包、真实任务或模型。新 direct 预览在重复与额外值并存时仍只给固定脱敏 HOLD；其他命令原样。未用原机、付费或改变正式门禁。
 
[机器回执](integration-receipt.json) · [实际证据](test-logs.md) · [独立复审](independent-review.md) · [下一轮](next-execution-prompt.md)
