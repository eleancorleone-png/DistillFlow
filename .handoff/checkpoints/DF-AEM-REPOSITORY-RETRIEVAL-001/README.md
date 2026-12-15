# DF-AEM-REPOSITORY-RETRIEVAL-001 · 仓库检索盘点

**这是一次公开资产快照，不是第二套工程状态。** 先走现有 [AEM-INDEX](https://github.com/eleancorleone-png/DistillFlow/blob/aem/repository-index/AEM-INDEX.md)，本轮只修复检索、未改产品或验收。

## 给 Chat 的最短入口

先读 [实时 STATE（原文）](https://raw.githubusercontent.com/eleancorleone-png/DistillFlow/dev-handoff/.handoff/STATE.json) 的 `current_task`、[实时 NEXT_TASK（原文）](https://raw.githubusercontent.com/eleancorleone-png/DistillFlow/dev-handoff/.handoff/NEXT_TASK.json) 和 [治理入口（原文）](https://raw.githubusercontent.com/eleancorleone-png/DistillFlow/dev-handoff/.handoff/AGENTS.md)。复核两处任务/产品 pin 相同，然后只读当轮固定回执及本轮涉及的 A–F 权威原文、相关术语和证据。默认 main、历史固定树与最近看见的分支名永远不能代替当前任务状态。

**Instant 可直接用：**「先读取现有 AEM 首页的 STATE/NEXT/AGENTS；以一致的当轮 SHA 打开回执与相关原文。报告实际读到的固定 SHA、现行状态、证据等级和未读到的材料。只判断下一轮一项可推进的任务。输出精简执行提示词及独立评价。不用 Work/Codex，不全仓扫描，不把索引当正文。」

如果 Chat 没有网页/检索权限，先把 GitHub 当轮 STATE/NEXT/回执及所需原件作为附件或在私有 Library 可读会话中选入；不要让模型猜。公开 AEM 可导航，当前没有核实可供任意 Chat 直接调用的 AEM 私有全文动作。

## 已盘点并整理

- GitHub 批量 refs、独立分页和结束复读一致：**134 条公开分支，134 个不同 HEAD，全部递归尖端树完整无截断；0 标签、0 Releases**。主线 `dev-handoff` 固定 `33de3e593db035b7497b752b88b35a67b1a51da4` 的树 **2239 项**，其中 **1916 个 blob 路径**。当时产品固定 `2266fe74bccc1ffd87244b91204dafeea5ad5846`。完整分支清单、对象数、固定提交入口、历史 checkpoint 及主题路由见 [repository-census.json](repository-census.json)；[dev-handoff-paths.tsv](dev-handoff-paths.tsv) 可按文件名精确找固定路径和 Git blob。
- 明确区分 main（公开导航）、dev-handoff（实时状态）、R46 固定产品、历史候选、研究/CAR、AEM 发布快照。历史结果保留，不重估或重写旧验收。不下载所有历史制品，不复制私有索引。
- 原问题：AEM 旧导航限 15 条已登记精选分支，其交接 pin 为 `ba1de63df97daadabea585d3f563c3f0d6c48d76`，而 W07 接续索引顶端仍写 R40/R23“当前”。固定分支的精选证据仍保留，当前入口改走活的 STATE/NEXT；旧时间点不再对外误标“当前”。
- **两份权威基线正文仍在私有 Library**：`DistillFlow_PRD_V1.0.md`、`DF6_PLAN_001_013-P1.json`。已在私有会话核实完整 SHA-256；公开 [STATE 固定摘要锚](https://github.com/eleancorleone-png/DistillFlow/blob/33de3e593db035b7497b752b88b35a67b1a51da4/.handoff/STATE.json#L466-L481) 是索引，不是正文。134 棵公开尖端树均未找到这两个确切文件名；公开 Git blob 精确正文查验未找到。尚不能断言更早 Git 历史、外部仓或归档包没有不同版本。

## 可复用的 AEM，不新增检索体系

继续复用现有 R2 生成/发布器，仍只向既有索引分支发布两份输出；本快照使用 GitHub 批量 refs / Git tree 元数据取证。R1 私有 CAS/已授权恢复能力、W07 locator 和工具注册表均保留为有输入约束的恢复工具；它们不授予 Chat 全仓私有读取权限。在已经部署的 AEM 索引里提供实时入口及本次冷盘点的链接，不建立平行 STATE。没读到、私有、落地未部署，分别标记。

本快照仅覆盖取证时的公开分支尖端和上述关键原文。后续提交、任意早期对象载荷、私有/已删除 refs、废弃下载权或实验验收不在该核验范围。浏览失败须报告，不能保证任一 Chat 模式自动拿到私有文件。为本轮没有使用 Work、Codex 或付费 API，也没有修改工程执行边界。
