# DistillFlow

**Verifiable, token-efficient context handoffs for AI coding.**  
**面向 AI 编程的低开销、可核验上下文交接。**

DistillFlow is a personal research project exploring how to transfer less context between AI sessions or models while preserving recoverable source material, critical constraints and pending work.

DistillFlow 是一个个人研究项目，研究如何减少 AI 编程会话与模型之间的交接负担，同时保留可恢复的原文、关键约束、待办事项与可追溯证据。

**Status / 状态：Research prototype · 研究原型。** This repository contains engineering candidates, reproducible experiments and evidence; V1 is not an installable release.

[Experiments / 实验](#selected-results--实验成果) · [Architecture / 架构](#target-architecture--目标架构) · [Reproduce / 复现](#quick-reproduction--快速复现) · [Repository index / 仓库索引](https://github.com/eleancorleone-png/DistillFlow/blob/aem/repository-index/AEM-INDEX.md)

## Why DistillFlow? / 为什么做 DistillFlow？

A new coding session often needs prior decisions, relevant source, constraints and unfinished work. Resending everything is expensive; an unchecked summary can omit important information. DistillFlow explores a third approach: select a compact or incremental handoff where appropriate, preserve source identity, and verify reconstruction before trusting the result.

新会话往往需要重新读取大量历史内容，而未经验证的摘要可能遗漏关键约束。DistillFlow 探索按需选择原文、紧凑编码或增量交接，并结合原文溯源与恢复校验。跨模型记忆共享、受控执行和可核验测量是长期研究方向，而非已交付的完整功能。

## Selected results / 实验成果

### Context handoff benchmark / 上下文交接基准

| Scenario / 场景 | Original / 原始 | Selected payload / 择短载荷 | Reduction / 减少 |
| --- | ---: | ---: | ---: |
| No previous version / 无前版 | 494 | 374 | 24.29% |
| With previous version / 有正确前版 | 494 | 260 | 47.37% |
| Both rounds combined / 两轮累计 | 960 | 726 | 24.38% |

Second-round comparison / 第二轮载荷对比（Token）：

```text
Original / 原文           494
Compact / 强制紧凑        397
Delta / 强制增量          298
Adaptive / 自适应择短     260
```

**Scope / 实验边界：** six fixed synthetic samples, `o200k_base`, exact reconstruction checked against original inputs. The benchmark measures handoff payload token counts, not real provider usage, costs, model comprehension or production compression performance. Shared control metadata, message wrapping and computation overhead are excluded. A stateless model given the reconstructed full text still reads that full text.

仅限六个固定合成样本；统计交接载荷而非真实 API 费用或模型输入节省，不外推生产效果。控制信息、消息包装及计算开销未纳入。

[Benchmark, methodology and reproduction / 原始基准、方法与复现](https://github.com/eleancorleone-png/DistillFlow/tree/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/token-benchmark-r1)

### Engineering evidence / 工程实验

| Area / 方向 | Demonstrated scope / 已有证据 |
| --- | --- |
| Core baseline / 核心基线 | Frozen W06 R1 Python candidate and synthetic regression suites / 冻结候选及合成回归 |
| Migration / 数据迁移 | Synthetic import exercises on Linux and Windows / 双平台合成导入演练 |
| Windows qualification / Windows 验证 | Hosted component runs and a reproducible original-host handoff package / 云端组件实测及原机复现工作包 |
| Evidence management / 证据管理 | AEM archive tooling and repository index / 归档工具与仓库索引 |

The Windows handoff package records 14 pinned inputs and 103 ZIP entries; package verification and tamper/missing-file rejection passed in the hosted environment. All five W07 native qualification lanes remain on hold in the referenced snapshot. This is a reproduction package, not an accepted product candidate.

Windows 复现工作包包含 14 项固定输入、103 个 ZIP 条目；云端已核验工作包及篡改、缺失拒绝测试。该快照中五条原生验收线仍为 HOLD，不等于原机验收通过。

[Windows handoff / 原机复现包](https://github.com/eleancorleone-png/DistillFlow/tree/081b37b0db983b806d2660d10b3c2a75a72716d5/personal/w07-cloud-q01-q04-r1/w07-original-host-handoff-r1) · [Package receipt / 回执](https://github.com/eleancorleone-png/DistillFlow/blob/081b37b0db983b806d2660d10b3c2a75a72716d5/personal/w07-cloud-q01-q04-r1/w07-original-host-handoff-r1/package-receipt.json) · [Hosted Windows run / 云端运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49157868247)

## Target architecture / 目标架构

Conceptual research architecture, not a claim of an integrated or deployed system. 下图表示研究目标及模块关系，不代表系统已完整集成或部署。

```mermaid
flowchart TD
    A["Source AI session / 源会话"] --> B["Source capture and constraints / 原文与约束"]
    B --> C["Project-scoped state / 项目隔离状态"]
    B --> D["Raw, compact or delta selection / 载荷择短"]
    C --> D
    D --> E["Reconstruction and validation / 恢复与校验"]
    E --> F["Target session or model / 目标会话或模型"]
    W["W07: execution, authorization, measurement / 执行、授权、测量"] -.-> E
    C -.-> G["AEM: evidence and archive index / 证据与归档"]
    W -.-> G
    E -.-> G
```

The handoff benchmark is a reference experiment, not an integrated production compressor. W07 studies runtime qualification and authorization boundaries; AEM organizes evidence without deciding acceptance.

交接载荷基准是独立参考实验；W07 研究原生运行验证与授权边界；AEM 管理证据和索引，不负责裁定验收。

## Development status / 研发状态

Evidence snapshot / 证据快照：2026-12-14. See AEM and lane-local receipts for newer work; this table is not a live acceptance registry.

| Module / 模块 | Status / 当前状态 | Evidence or remaining boundary / 证据或剩余边界 |
| --- | --- | --- |
| W06 R1 core / 核心基线 | Frozen candidate / 冻结候选 | Bounded offline synthetic scope / 有限离线合成范围 |
| Token optimization / Token 优化 | Benchmark available / 已有基准 | No production usage claim / 未证明生产节省 |
| Migration / 迁移 | Synthetic exercise / 合成演练 | No credentials or active authority restored / 不迁移凭证或恢复运行权限 |
| W07 Q01–Q04 | Native integration in progress / 原生集成中 | Q01 storage, Q02 source identity, Q03 FILE/RT loss, Q04 authorization and custody remain qualification gates / 受保护存储、来源身份、丢失检测及授权保管仍待验收 |
| AEM | Archive and index available / 已有归档与索引 | Index is not an acceptance verdict / 索引不等于验收 |
| V1 | Not released / 未发布 | Personal and formal acceptance not established by this snapshot / 本快照未证明个人版或正式版验收 |

## Quick reproduction / 快速复现

Install Git and Python 3. These commands check out an exact archived source revision and run the W06 offline synthetic suite. No model API or key is needed.

安装 Git 和 Python 3 后，在新目录运行。以下命令固定源码版本，执行 W06 离线合成测试，无需模型 API 或密钥。

```sh
git clone --single-branch --branch w06-r1 https://github.com/eleancorleone-png/DistillFlow.git
cd DistillFlow
git checkout --detach 963685eecf5599109d6c8837c550fdc153bff5fc
python -S -B -m unittest discover -s tests -p test_W06.py -v
```

Expected / 预期：the unittest runner reports the test results; success is limited to the selected offline suite, not native Windows qualification. Consult the pinned source for test prerequisites and scope.

## Repository guide / 仓库导览

The default `main` branch is a public entry point; development candidates, research and evidence live on separate branches. `dev-handoff` is an engineering archive, not a release branch.

默认分支是公开导航入口，研发候选、研究与证据分布在不同分支。`dev-handoff` 是工程交接归档，而非发布分支。

| Start here / 从这里开始 | Scope / 内容 |
| --- | --- |
| [W06 R1 frozen source / 固定源码](https://github.com/eleancorleone-png/DistillFlow/tree/963685eecf5599109d6c8837c550fdc153bff5fc) | Core candidate and offline tests / 核心候选与离线测试 |
| [Token benchmark / 载荷基准](https://github.com/eleancorleone-png/DistillFlow/tree/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/token-benchmark-r1) | Data, methodology and reproducibility / 数据、方法与复现 |
| [Linux / Windows migration / 迁移演练](https://github.com/eleancorleone-png/DistillFlow/tree/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/migration-r1) | Synthetic import / 合成导入 |
| [W07 original-host handoff / 原机复现](https://github.com/eleancorleone-png/DistillFlow/tree/081b37b0db983b806d2660d10b3c2a75a72716d5/personal/w07-cloud-q01-q04-r1/w07-original-host-handoff-r1) | Controlled reproduction and native gates / 受控复现与原生门槛 |
| [AEM repository index / 分类索引](https://github.com/eleancorleone-png/DistillFlow/blob/aem/repository-index/AEM-INDEX.md) | Versioned research and engineering entries / 研发与研究入口 |
| [Historical archive guide / 历史归档说明](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/MAINLINE-AUDIT-NAVIGATION-20261212.md) | Historical evidence navigation / 历史证据导航 |
| [MITA research / 独立信任研究](https://github.com/eleancorleone-png/DistillFlow/blob/5f15cc589e0817c3dfcbc3515346f80c293c6b12/research/mita/README.md) | Historical research, not formal Q04 evidence / 历史研究，非 Q04 正式证据 |
| [CAR experiment / CAR 支线](https://github.com/eleancorleone-png/DistillFlow/blob/f13bc41b4082b5f1ea314289d0a1d95ddd40b07f/experiments/chatagent-runtime/README.md) | Separate ChatAgent Runtime research / 独立研究支线 |
| [Research drafts / 研究草稿](https://github.com/eleancorleone-png/DistillFlow/blob/611c174cb5b6b1ae0ac2b59cec09967ff4cc5327/research/DF-RESEARCH-001/README.md) | Working drafts, not published papers / 工作草稿，非已发表论文 |

## License and feedback / 许可证与反馈

**License decision pending / 许可证待确认。** Public visibility alone is not an open-source license. No new license or permission to redistribute, modify or commercially use project materials is granted by this README. Existing applicable third-party licenses and platform terms remain unaffected.

欢迎通过 [GitHub Issues](https://github.com/eleancorleone-png/DistillFlow/issues) 提出可复现问题、反例和研究反馈。请附上固定提交、运行环境及最小复现，不提交密钥、私有日志或敏感主机信息。Feedback and reproducibility reports are welcome; please do not include secrets or private host data.

## Maintainers / 维护入口

[Actions → AEM repository index](https://github.com/eleancorleone-png/DistillFlow/actions/workflows/aem-repository-index.yml) shows refresh records. Authorized maintainers can manually run the workflow on `main`. Updates to `main` trigger refresh; other branches are covered by the scheduled scan. AEM updates the separate index branch only, without changing product source, frozen evidence or this README.

有写权限的维护者可手动刷新 AEM 索引。索引仅更新独立分支，不修改产品源码、实验原件或首页；固定提交的复现入口不会被覆盖。
