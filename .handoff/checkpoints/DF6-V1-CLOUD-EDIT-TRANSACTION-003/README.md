# V1 安装后离线编程事务 · 003

已实际验证公开合成 `half` 样例的纵向流程。固定候选 [`5d5f83892dcbd5e3728c2a238041acb31fdd73ef`](https://github.com/eleancorleone-png/DistillFlow/commit/5d5f83892dcbd5e3728c2a238041acb31fdd73ef)，可从源重建版本 `0.3.0`，两平台同包摘要 `bdf3f0b25d7afe625250b182fbffa71620295d582868d76113011cd60ae9a271`（525,508 B，62 个有效载荷文件）。未发布成品或上传二进制存档。

Windows 普通用户验证安装包，既有 prepare→preview 后展示固定差异，以产品外检查器事先独立计算的两份合成审批值执行，复用 `PatchTransaction` 仅在隔离副本应用。基线 1 通过、1 失败；候选 2/2 通过；13 项拒绝不创建事务，原样例 SHA-256 不变。新进程只读回执与同事务重入均回到同一 `VERIFIED`、`release=false`；读回未修改受测日志与文件，进程启动遥测未测。不是任意代码编辑器、人类独立审批或模型派发能力。

[四项云端 CI](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49922355006)全通过：Windows 原生 446/446，Linux 302 测试通过、144 个 Windows 特定测试跳过；实际 Linux 安装、Windows staging 和真实普通用户安装均通过。首次实现已通过，复审后补文档，最终同一新包全量复跑通过。

Q01、Q02、Q04、FILE 的历史、真实独立授权和原生运行资格本轮无新增；R51 不等待原机，R58 Linux 仍仅验证解析策略。OD02、真实模型/数据、所有者原机、正式 W07/W08/V1 或发布均未执行或通过。

[机器回执](integration-receipt.json) · [日志](test-logs.md) · [冷复审](independent-review.md) · [云端约束](https://github.com/eleancorleone-png/DistillFlow/blob/84187cc0c93ecddef9c90c23e6bcd5b40d453506/.handoff/checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/owner-cloud-scope.md)

[下一轮提示词](next-execution-prompt.md)：原版 R58 Win32 只读核验。独立备选席还发现 Q03-RT 已有离线复核但未纳入 launcher；因真实原生只读证据是当前缺口，本轮不新增入口。
