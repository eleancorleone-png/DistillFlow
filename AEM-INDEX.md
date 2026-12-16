# DistillFlow 仓库导览

## Chat Instant · 先读当前入口

先读 dev-handoff 的现行入口；以下固定快照只作复核，不以索引生成时间推定当前状态。

当前 V1 工程： [005 同包安装与工程放行回执](https://github.com/eleancorleone-png/DistillFlow/tree/537a22cf8aa9172f960da7393b690fcaa89e2d16/.handoff/checkpoints/DF6-V1-CLOUD-PRODUCT-UNBLOCK-005) · [条款 G](https://github.com/eleancorleone-png/DistillFlow/blob/537a22cf8aa9172f960da7393b690fcaa89e2d16/.handoff/governance/stage-six-capability-progression-and-deadlock-policy.md) · [013-P2 能力门](https://github.com/eleancorleone-png/DistillFlow/blob/537a22cf8aa9172f960da7393b690fcaa89e2d16/.handoff/checkpoints/DF6-V1-CLOUD-PRODUCT-UNBLOCK-005/013-P2.md) · [AEM 工程事实及覆盖说明](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/governance/prompt-workflow/README.md)。开发与合成集成不是正式验收；以实时当前对象和原权威为准。

- [当前状态 STATE](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/STATE.json) · [索引构建时固定快照](https://github.com/eleancorleone-png/DistillFlow/blob/537a22cf8aa9172f960da7393b690fcaa89e2d16/.handoff/STATE.json)
- [接续 NEXT_TASK](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/NEXT_TASK.json) · [索引构建时固定快照](https://github.com/eleancorleone-png/DistillFlow/blob/537a22cf8aa9172f960da7393b690fcaa89e2d16/.handoff/NEXT_TASK.json)
- [治理 AGENTS](https://github.com/eleancorleone-png/DistillFlow/blob/dev-handoff/.handoff/AGENTS.md) · [索引构建时固定快照](https://github.com/eleancorleone-png/DistillFlow/blob/537a22cf8aa9172f960da7393b690fcaa89e2d16/.handoff/AGENTS.md)

取回顺序：固定当前 dev-handoff 提交 → 在该提交读 STATE.current_task、NEXT_TASK 与 AGENTS → 按 STATE 的 checkpoint、receipt、product_commit 及 AGENTS 固定治理原文取证。若入口不一致或缺失，标记未核实；不要扫全仓或把导航当授权。PRD V1.0 和 013-P1 原件仅从获授权 Library 读取。
- [历史树普查](https://github.com/eleancorleone-png/DistillFlow/blob/537a22cf8aa9172f960da7393b690fcaa89e2d16/.handoff/checkpoints/DF-AEM-REPOSITORY-RETRIEVAL-001/README.md)（历史定位，不代表最新状态）

[项目首页](https://github.com/eleancorleone-png/DistillFlow#readme) · [手动刷新与运行记录](https://github.com/eleancorleone-png/DistillFlow/actions/workflows/aem-repository-index.yml)

DistillFlow 面向个人使用，研究如何减少 AI 项目交接的上下文负担，并保留可追溯的证据。研发、个人实测和研究草稿分布在不同分支；默认分支不代表完整项目。

先看主线冻结基线，想复现实验再进入 W07 或 Token/迁移分支。以下是 Git 提交快照，不是验收声明。

| 想看什么 | 为什么去这里 | 固定入口 |
| --- | --- | --- |
| 默认分支 | 先读首页；默认分支不代表全部研发成果。 | [提交树](https://github.com/eleancorleone-png/DistillFlow/tree/761e94511082a34fda2d1501cd2a4b7b9243ebd5) |
| 主线冻结基线 W06 R1 | 可审查的候选源码与合成测试；不等于完整产品或 Windows 验收。 | [基线说明](https://github.com/eleancorleone-png/DistillFlow/blob/963685eecf5599109d6c8837c550fdc153bff5fc/README.md) |
| 工程交接与 AEM | 含历史交接记录及 AEM 本地归档；旧状态文件不是当前任务入口。 | [AEM R4 测试回执](https://github.com/eleancorleone-png/DistillFlow/blob/c92b1203e4e4178e776ed4af4718ffaa9a170109/.handoff/model-tools/df-aem-001/r1/unattended-archive-r4-result.json)、有入口缺失或尚未复核 |
| W07 个人版 | 云端 Windows 受控实验与原机复现包；不代替原机实测或验收。 | [原机复现入口](https://github.com/eleancorleone-png/DistillFlow/blob/081b37b0db983b806d2660d10b3c2a75a72716d5/personal/w07-cloud-q01-q04-r1/w07-original-host-handoff-r1/START-HERE.md)、[复现包回执](https://github.com/eleancorleone-png/DistillFlow/blob/081b37b0db983b806d2660d10b3c2a75a72716d5/personal/w07-cloud-q01-q04-r1/w07-original-host-handoff-r1/package-receipt.json) |
| W07 Q01/Q04 云端候选 | 两个持久组件的云端 Windows、失败谱系和原机准入；未集成验收。 | [双线结果与操作卡](https://github.com/eleancorleone-png/DistillFlow/blob/37759239aa53f779fc59505b3b9e35890ac63e58/personal/w07-cloud-dual-r1/README.md) |
| W07 Q01/Q04 只读增量 | 独立复核的云端只读对账和观察身份；原机与真实授权仍为 HOLD。 | [新增试验与边界](https://github.com/eleancorleone-png/DistillFlow/blob/4f3b60514305a410cb7611b74fee8e375af6739c/personal/w07-cloud-dual-r2/README.md) |
| W07 主线云端整合 | 云端组件证据与剩余原机门槛；尚未原机验收。 | [主线入口](https://github.com/eleancorleone-png/DistillFlow/blob/27e6076410da9767fa9cbf8561bb30c146528a59/personal/w07-cloud-mainline-final-r1/README.md) |
| W07 纵向联调 | Q04 与 Q03 云端夹具和 Q01 缺件核查；不代替原机验收。 | [联调入口](https://github.com/eleancorleone-png/DistillFlow/blob/592850b564693c875bd77b595009b8b2afd45621/personal/w07-cloud-vertical-r1/README.md) |
| W07 W 一次读取 | 云端组件证据与 Q01/Q03 进展；原机 HOLD。 | [本轮结果](https://github.com/eleancorleone-png/DistillFlow/blob/e292722723481eed87256ed6bf4e2e7c7977c0e9/personal/w07-cloud-wread-r1/README.md) |
| W07 Q04 读后中断 | 云端固定夹具只读对账，无原机验收。 | [本轮结果](https://github.com/eleancorleone-png/DistillFlow/blob/43e2c5a7cae282835e38a55d23ee49f1da4ea618/personal/w07-cloud-wread-r2/README.md) |
| W07 Q04 终态回执 | 已提交终态只读回查；云端夹具，不代替原机。 | [本轮结果](https://github.com/eleancorleone-png/DistillFlow/blob/50a2f1608144106efb3581e48c516edb1deacebe/personal/w07-cloud-wread-r3/README.md) |
| Token 与迁移实验 | 固定样本基准与合成导入演练；不外推为生产节省或原机迁移。 | [Token 基准](https://github.com/eleancorleone-png/DistillFlow/blob/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/token-benchmark-r1/README.md)、[迁移演练](https://github.com/eleancorleone-png/DistillFlow/blob/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/migration-r1/README.md) |
| CAR 支线 | 架构、研究及受控原型；独立于 DistillFlow V1。 | [CAR 导览](https://github.com/eleancorleone-png/DistillFlow/blob/f13bc41b4082b5f1ea314289d0a1d95ddd40b07f/experiments/chatagent-runtime/README.md) |
| MITA 历史研究 | 独立信任边界研究；非 Q04 正式证据。 | [研究说明](https://github.com/eleancorleone-png/DistillFlow/blob/5f15cc589e0817c3dfcbc3515346f80c293c6b12/research/mita/README.md) |
| 论文草稿 | 工作草稿；未据此宣称投稿或录用。 | [草稿与证据索引](https://github.com/eleancorleone-png/DistillFlow/blob/611c174cb5b6b1ae0ac2b59cec09967ff4cc5327/research/DF-RESEARCH-001/README.md) |

机器索引：[repository-index.json](repository-index.json)。
AEM 只统计允许列表内已抓取的提交树。仅链接与已登记 Git blob 一致的精选文件；不读取证据载荷、不汇总私有路径、不读取未登记分支、不判定原机或产品验收。
