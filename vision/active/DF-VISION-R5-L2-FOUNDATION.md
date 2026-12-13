---
document_id: DF-VISION-R5-L2-FOUNDATION-001
date: 2026-12-14
parent_revision: R5
strategic_amendment: DF-VISION-R5-CAR-MULTIPROVIDER-001
amendment_base_commit: 6eb76b02898f318b8b2d987d8f179b5989e33f1b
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
| CAR 跨厂商通用 AI 对话运行时 | 以厂商无关任务协议组织获准的 ChatGPT、Claude、Gemini、Dot 及其他智能资源；模型可发现、委托、协作、追踪和在限定条件下切换执行器；人机半人工协作优先，复杂判断交给适当智能 | [CAR 架构](https://github.com/eleancorleone-png/DistillFlow/blob/f13bc41b4082b5f1ea314289d0a1d95ddd40b07f/experiments/chatagent-runtime/requirements/CAR-REQ-CHANGE-002-R1/PRODUCT-ARCHITECTURE.md)、[状态](https://github.com/eleancorleone-png/DistillFlow/blob/f13bc41b4082b5f1ea314289d0a1d95ddd40b07f/experiments/chatagent-runtime/STATE.json)：P2 只读研究放行记录；PRD HOLD，正式验收 false，普通 Chat 合成证据有限，Windows 客户端未测；不得视为现有自动调度能力 |
| AEM 证据与工程记忆 | 任务前定位可信原件和版本、任务中收集获准证据、任务后核验回执、归档和恢复；让模型引用真实资产而非重复猜测 | [R1](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/model-tools/df-aem-001/r1/README.md)、[自动归档回执](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/model-tools/df-aem-001/r1/unattended-archive-r4-result.json)、[R2](https://github.com/eleancorleone-png/DistillFlow/blob/ed13d025e356f41d1b7b546deb3934e70de7821a/.handoff/model-tools/df-aem-001/r2/README.md)：局部候选、合成测试和真实 GitHub 导航发布证据；非全平台无人值守、非独立信任域证明 |
| 模型工具注册表/工具指南 | 以机器可读目录及简明指南，使模型查询现有智能工具、程序及证据工具，了解用途、调用契约、版本、前置条件、权限、成本、已验证范围及替代项 | [目录检查点](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/checkpoints/DF-Model-Tools-Catalog-v1-008ff2cb.json)、[工具归档](https://github.com/eleancorleone-png/DistillFlow/blob/44d42bdb4715061fc2e6781b1be38fd371aca6a0/.handoff/model-tools/v1/README.md)：五项候选，元数据有限审查通过，单项执行未重跑，生产集成未建立 |

CAR 的模型可调用工具接口是目标架构，而不是平台已经支持模型自主创建 Chat 或无限调用订阅的声明。普通 Chat 与 SIWC 轨道保持原有区分，SIWC 资格和费用未证实则禁用；实际人工协同与自动执行逐动作区分。仅使用已授权、平台支持的接口和资源，禁止绕过确认、额度、权限、费用或平台限制。CAR 自身的 L2 半人工交付级别与 DistillFlow L2 不等价，CAR 更高自治级别不作为 L2 最小闭环前置。原冻结 Bridge 不解冻。

### 01A CAR 多厂商战略修订（DF-VISION-R5-CAR-MULTIPROVIDER-001）

**定位与范围。** CAR 作为 L2 核心智能执行基础设施，不另立战略支线；多厂商兼容性自核心设计开始纳入。ChatGPT 普通 Chat 为既有基线，Claude（Anthropic）、Gemini（Google）为优先适配候选；Dot 及其他经资格验证的 Agent 仍可作为合法执行通道。新增平台不意味着已有接入权限或可用订阅；MCP、插件、连接器及客户端扩展仅在官方允许、用户授权且资格核验后使用，MCP 不等于可外部主动启动会话。API 与本地模型是并列候选路径，不强制 API 独占，不将订阅等同免费 API，不绕过人工确认、区域、费用、额度或访问限制。

**架构与协同。** 统一任务、会话交接、结果回执、状态查询、取消与恢复契约；适配器隔离厂商、产品、模型版本、输入输出和平台能力差异。复用 L2 工具注册表、资源编排和权限设施，不重复建立调度、存储或授权体系。注册表记录厂商/产品/模型及版本、请求与实际验证能力、合法接入及会话启动条件、人工确认要求、额度与计费来源、工具和文件能力、数据边界、当前可用性、历史质量及证据时效；未知能力不得作为已具备能力调度。DistillFlow 负责全局选择与上下文协调，CAR 负责获准对话任务委托及运行状态，AEM 负责原件、回执与证据的归档和查证。支持串行、并行、竞争、协作及跨厂商交叉验证；按实际证据动态分工，限制预算、并发、递归深度和终止条件。确定性程序优先承担机械任务。不同厂商不是正式独立性的充分证明；跨模型数据传递必须满足项目隔离、最小必要上下文及独立数据授权，迁移不继承原执行权限。

**高可用与恢复。** 识别故障、记录已确认状态、隔离受影响通道、核验替代通道资格与授权，才可接续明确允许迁移的任务。执行结果未知、回执丢失或存在外部副作用时先对账，禁止自动重试、盲目重新派发或重复写入/计费；恢复后核对原任务与替代任务的结果。不得以不同产品或厂商名称证明故障域独立。可用性与容灾收益须实测，当前用户观察只构成研究假设。

**候选实施顺序（非授权）。** 继承现有 CAR 成果及门禁 → 厂商无关协议和适配契约 → ChatGPT 半人工闭环 → Claude 与 Gemini 官方接入资格及合成闭环（前置允许时可并行）→ 工具注册表与 AEM 集成 → 跨厂商协作和安全恢复 → 真实任务对照。完整多厂商接入与全自动无人值守不得成为 V1 或既有 CAR 阶段的新增硬门；平台不支持时保留受限/阻塞记录，实际 L2 范围及门禁另行批准。

AEM 的自动化应优先减少查找、交接和归档机械成本，并提升证据可追溯性；真实可信度仍依赖来源、原件、独立性、适用条件及验证，哈希一致性和自动归档本身不证明真实性、审查独立性或实际效果。私有证据与公开 GitHub 分离。工具目录查询不产生调用授权；模型按需获取短描述和必要契约，遇缺件、版本冲突、未验证能力或未知终态先停止并对账。

## 02 L2 完整能力边界（候选）

| 能力 | 最小目标 |
| --- | --- |
| CAR | 厂商无关任务协议、获准智能资源委托、任务交接、结果回执、人机协作，以及经验证的跨厂商适配与安全迁移候选 |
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

CAR 增量实验候选：逐平台真实任务闭环、订阅资源及费用归属、模型升级兼容性、跨厂商上下文一致性、任务委派、协作质量增益、冷复审有效性、通道故障及恢复、未知终态与重复副作用防护、权限撤销和 AEM 回执完整性。对同类任务分别比较原生人工 Chat、单厂商 CAR、合规多厂商 CAR 及其他获准执行基线，记录成功率、质量、故障率、恢复时间、人工参与和全成本；跨模型比较控制任务、预算、权限及评价，单模型增强对照另行报告。未运行实验均为 not_run；静态、合成、实测、集成和正式验收严格区分，不能预先承诺收益。

复用 [Token 基准](https://github.com/eleancorleone-png/DistillFlow/blob/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/token-benchmark-r1/README.md)：六个固定合成样本，第二轮有正确前版 494→260，47.37%；两轮 960→726，24.38%，仅交接载荷，不等同实际供应商费用或模型输入节省。[迁移演练](https://github.com/eleancorleone-png/DistillFlow/blob/c825bfcc982f14bdce28b96cf7bd807f783cb8eb/personal/migration-r1/README.md) 为 Linux/Windows 合成导入证据，非真实生产迁移、原机恢复或跨物理设备资格。将二者作为已有评价和资产迁移候选，不另立新战线。

## 05 不变条件

V1 原 PRD 与正式工程验收不变；CAR 原有双轨、Windows 原生、最小权限、独立复审、成本硬门及 HOLD 保持；AEM 和工具目录原有范围不变；不自动解冻 MITA、DF-RL-01 或旧 Bridge。DF-FR 仍为 V1 验收后可单独批准的独立模拟研究支线，按需复用 L2 已获准能力，不阻塞主线或预支潜在收益。其他领域 L4、L5、L6 和高级机制继续休眠。

本文件不授权新研发、真实 Chat 自动派发、平台授权升级、额外付费、生产集成、资金操作或验收晋级。当前状态以各原始工程契约和最新受信记录为准。
