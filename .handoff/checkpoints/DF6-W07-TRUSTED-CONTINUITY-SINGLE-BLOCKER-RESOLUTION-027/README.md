# R27 · 共同回滚单阻塞攻坚

固定基线：[R26](https://github.com/eleancorleone-png/DistillFlow/tree/26ee4b4c32c29eb1fd845fc91159ae1f52318344/.handoff/checkpoints/DF6-W07-AUTHENTIC-DEPENDENCY-INTEGRATION-AND-ACCEPTANCE-CLOSURE-026)。本轮执行 A/B/C/D，只碰共同回滚及实际 FILE 接入，不扩建 Q02、Q04、Q01 或 RT。

**主卡点未解除。** 原机确认 TPM 2.0 已就绪，但未证实有项目可用、不能与应用一同恢复的独立状态锚；没有执行 NV 写入、所有者授权查询、生产操作或付费开通。外置合格状态仍是客观最低条件，见 [依赖闭合与资格条件](./dependency-closure.json)。

## 改变了什么

Codex 实现 R27 版本化 FILE 入口、受保护 live 连接钉和外部见证适配：R27 ALPN 要求双方匹配域/存储框架，现有签名帧保持任务与操作等精确绑定；同一原任务只在独立方预登记为 NEW 后才能原子消耗，不从空库补登、不回退旧本地见证。预约丢回执、失败或来源不明只复核/HOLD，不重发。部署采用与真实独立资格未成立。无合格见证时真正新任务也要等待，牺牲可用性而不放宽保护。

原机真实 FILE/B23（普通文件）经过 R27→R26 HMAC/PID→E2/R1，合成新任务读取 102,000 字节并返回候选；应用恢复而见证存活、应用和见证都恢复但没有实时权威，两种情况均在读取前 HOLD。**反证保留**：见证一起恢复到旧 NEW、并被错误重新准入时，仍能得到两次签名预约，不能据此推断实际读了两次，也不能宣称解决全域或活内存回滚。TLS、角色和授权是模型。

原机完整固定回归 **31 组历史 + 22 组既有专项 + 2 组新增专项**，另有 3 项防错；首次冻结的行尾冲突整改后通过。旧 284 项源码摘要一致。既有 AEM 四项私有材料逐字节回读一致，AEM 不具外部见证资格。

[工程增量](./engineering-delta.json) · [26 项对账](./remaining-engineering-gaps.json) · [原机复跑与 TPM/独立域评估](./original-host-replay.md) · [首败与回归](./regression-results.json) · [独立冷审](./independent-review.json) · [资源执行](./resource-execution.json) · [八维主评](./self-assessment.md)。

跟踪缺口、正式验收、真实部署与独立资格新增均为 **0**。下一步最小条件是确定并核证不会同退的真实权威：现成合格的独立服务，或经批准的项目专用 TPM NV 锚及独立防重置策略。只有完成真实恢复和角色证据才能解除主卡点；不重复同机夹具。
