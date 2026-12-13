---
document_id: DF-VISION-R5-L2-FOUNDATION-001
date: 2026-12-14
parent_revision: R5
parent_commit: 90e44bcdd175ce3a5a5743a9e175520317138660
status: strategic_active_exploratory_unfrozen
v1_prd_change: false
implementation_authorization: false
formal_acceptance_change: false
external_cost_authorization: false
---

# L2 智能资源组织与执行系统

Owner 决策：CAR、AEM、模型工具注册表全部纳入 DistillFlow L2 核心架构，不再把 CAR 规划成新增独立战略支线。原有工程项目、分支、版本、验收和权限制度保持独立，纳入战略不等于已集成、完成或授权实施。当前唯一正式主线仍是 V1，V1 验收后另行批准 L2 研发；现有获准辅助能力可以继续按原权限使用，不扩大 V1 PRD。

## 01 三项核心基础设施

| 组成 | 职责及模型使用方式 | 已归档边界 |
| --- | --- | --- |
| CAR 智能调用 | 将获准的普通 Chat、Dot 及其他 AI 资源作为可发现、可委托、可追踪的智能工具；人机半人工协作优先，复杂判断交给适当智能 | [CAR 架构](https://github.com/eleancorleone-png/DistillFlow/blob/f13bc41b4082b5f1ea314289d0a1d95ddd40b07f/experiments/chatagent-runtime/requirements/CAR-REQ-CHANGE-002-R1/PRODUCT-ARCHITECTURE.md)、[状态](https://github.com/eleancorleone-png/DistillFlow/blob/f13bc41b4082b5f1ea314289d0a1d95ddd40b07f/experiments/chatagent-runtime/STATE.json)：P2 只读研究放行记录；PRD HOLD，正式验收 false，普通 Chat 合成证据有限，Windows 客户端未测；不得视为现有自动调度能力 |
| AEM 证据与工程记忆 | 任务前定位可信原件和版本、任务中收集获准证据、任务后核验回执、归档和恢复；让模型引用真实资产而非重复猜测 | [R1](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/model-tools/df-aem-001/r1/README.md)、[自动归档回执](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/model-tools/df-aem-001/r1/unattended-archive-r4-result.json)、[R2](https://github.com/eleancorleone-png/DistillFlow/blob/ed13d025e356f41d1b7b546deb3934e70de7821a/.handoff/model-tools/df-aem-001/r2/README.md)：局部候选、合成测试和真实 GitHub 导航发布证据；非全平台无人值守、非独立信任域证明 |
| 模型工具注册表/工具指南 | 以机器可读目录及简明指南，使模型查询现有智能工具、程序及证据工具，了解用途、调用契约、版本、前置条件、权限、成本、已验证范围及替代项 | [目录检查点](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/checkpoints/DF-Model-Tools-Catalog-v1-008ff2cb.json)、[工具归档](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/model-tools/v1/README.md)：五项候选，元数据有限审查通过，单项执行未重跑，生产集成未建立 |

CAR 的模型可调用工具接口是目标架构，而不是平台已经支持模型自主创建 Chat 或无限调用订阅的声明。普通 Chat 与 SIWC 轨道保持原有区分，SIWC 资格和费用未证实则禁用；实际人工协同与自动执行逐动作区分。仅使用已授权、平台支持的接口和资源，禁止绕过确认、额度、权限、费用或平台限制。CAR 自身的 L2 半人工交付级别与 DistillFlow L2 不等价，CAR 更高自治级别不作为 L2 最小闭环前置。原冻结 Bridge 不解冻。

AEM 的自动化应优先减少查找、交接和归档机械成本，并提升证据可追溯性；真实可信度仍依赖来源、原件、独立性、适用条件及验证，哈希一致性和自动归档本身不证明真实性、审查独立性或实际效果。私有证据与公开 GitHub 分离。工具目录查询不产生调用授权；模型按需获取短描述和必要契约，遇缺件、版本冲突、未验证能力或未知终态先停止并对账。

## 02 L2 完整能力边界（候选）

| 能力 | 最小目标 |
| --- | --- |
| CAR | 获准智能资源委托、任务交接、结果回执及人机协作 |
| AEM | 原件定位、证据保管、版本追踪及回读 |
| 工具注册表 | 能力发现、契约、版本、状态、限制和指引 |
| 工具制造 | 优先复用，按真实缺口开发可验证小工具 |
| 资源编排 | 预算、成本/额度区分、程序优先、模型路由 |
| 受控执行 | 明确权限、任务状态、恢复、取消、撤销及已知效果核验 |
| 独立验证 | 原件、反例、测试与回归；独立性单独验证 |
| 基础认知资产 | 保存可复用方法、程序、失败与适用范围，供 L3 深化 |
| 数据迁移 | 获准资产可导出、导入与恢复，不继承原权限 |

复用现有工具目录中的 local-evidence、github-evidence、task-queue、receipt-check、packet-preflight。选择合适的既有工具优于重建；工具能力、权限和运行环境需分别验证，不能因登记而自动派发。

## 03 统一工作闭环

主控模型明确任务和授权 → 工具注册表查询候选 → AEM 获取经核验原件 → 选择 CAR 或普通程序 → 在程序约束和许可下执行 → 真实回执及独立验证 → AEM 归档 → 目录/资产索引按获准流程更新 → 后续任务按需复用。

模型负责认知劳动和复杂判断，程序承担确定性机械工作。尽量共享任务 ID、项目、版本、来源、资源、状态和回执契约，避免重复建三套调度、存储或权限系统；本段是接口方向，不是已冻结接口规格。AEM 保存证据并不替代 L3 的知识提炼、认知编译与泛化验证。

## 04 最小交付与反哺评估

建议先选择真实、低风险编程任务族，建立人工普通 Chat 基线，复用现有 AEM 和工具候选，按原 CAR 契约验证获准的半人工协作；再逐项验证独立组件和组合系统。正式 L2 规划、验收阈值与预算另行批准。允许必要人工确认，不为追求无人值守绕过控制。无授权的步骤保持阻塞，不自行重试或改变平台权益。

采用同模型/版本、同任务、同输入、同风险、同预算及同评价的可比基准，记录真实有效交付、人工启动/中转/异常决策、任务耗时、查找及归档成本、返工、证据缺失、权限和恢复；区分模拟、实测、集成和正式验收。只有证实净收益后才扩大范围。把原生平台与增强系统的差异分开报告。

复用 [Token 基准](https://github.com/eleancorleone-png/DistillFlow/blob/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/token-benchmark-r1/README.md)：六个固定合成样本，第二轮有正确前版 494→260，47.37%；两轮 960→726，24.38%，仅交接载荷，不等同实际供应商费用或模型输入节省。[迁移演练](https://github.com/eleancorleone-png/DistillFlow/blob/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/migration-r1/README.md) 为 Linux/Windows 合成导入证据，非真实生产迁移、原机恢复或跨物理设备资格。将二者作为已有评价和资产迁移候选，不另立新战线。

## 05 不变条件

V1 原 PRD 与正式工程验收不变；CAR 原有双轨、Windows 原生、最小权限、独立复审、成本硬门及 HOLD 保持；AEM 和工具目录原有范围不变；不自动解冻 MITA、DF-RL-01 或旧 Bridge。DF-FR 仍为 V1 验收后可单独批准的独立模拟研究支线，按需复用 L2 已获准能力，不阻塞主线或预支潜在收益。其他领域 L4、L5、L6 和高级机制继续休眠。

本文件不授权新研发、真实 Chat 自动派发、平台授权升级、额外付费、生产集成、资金操作或验收晋级。当前状态以各原始工程契约和最新受信记录为准。
