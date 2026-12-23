# DistillFlow V1.5 · P289 收敛结论与 Owner 审阅

2026-12-23 (UTC+08)｜固定证据树 `36abc7d9a8564eb62110ef225e7ea648d46d1aed`｜P288 后 Owner 已批准按自然工程需求收敛，不制造任务、不降低标准。

**研发阶段：CONVERGED_FOR_OWNER_REVIEW。G0/G1：已正式接受限定范围。G2：NOT_ESTABLISHED / HOLD。**
本次结项是停止当前边际价值不足的研发/重复试验，不是 G2 通过、通用产品验收、发布、或自动启动 L2/V1.6。保留所有原始失败与验收标准。

## 1. 产品实际可用范围

依据[冻结 PRD](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/vision/prd/DF-PRD-V1.5-DRAFT-01.md)、[Owner 批准状态](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/vision/prd/DF-PRD-V1.5-STATUS.md)及 [P207 正式限定接受](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-207-owner-scoped-g0g1-acceptance.json)。首发承诺是一个受支持的托管 Dot 对话，为 Owner 选定且获准的公开 DistillFlow 记录提供精确只读接续与可独评的新判断，不是所有项目或模型的通用增强。

| 需求 | 结论 |
|---|---|
| FR01 一窗接续 | **已验证限定范围**：[P115](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-115-actual-f03-public-read-and-judgment.json) 真实 F03 1819B 冻结读取及独评判断；[P118](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-118-actual-natural-public-update-and-action.json) 自然更新 3749B，产生新判断。同一可见对话无人工重贴背景；不宣称后续测量已执行。 |
| FR02 最小授权 | **部分验证**：[P205](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-205-actual-public-negative-controls.json) 错项目、错版本、撤销实际拒绝且零正文；仅撤销有逐项独立绑定核验，前两项直接观察+聚合日志。全权限生命周期、同名项目隔离、独立 worker 身份仍未全面证明。 |
| FR03 不猜状态 | **限定验证**：真实 HOLD/UNKNOWN 与许可、调度、执行、结果分离已在记录中使用；并未实测所有断线、过时导航、不可见工具及 UI 故障。 |
| FR04 可追溯/最少暴露 | **限定验证**：真实固定源、版本、摘要和服务端回执；P118 独立数据库投影截断，不能称全行独立验证。[P199](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-199-migration-and-dialogue-provenance.json) 可见对话核查不等于隐藏传输证明，[P104](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-104-ordinary-dialog-correlation.json) 不证明同一会话中不同 worker 身份隔离或跨管理域保管。 |
| FR05 写回 | **未开放、未验收**：原 PRD 可选，只有读权限，无隐式写权。 |
| NFR01 可用与回退 | **部分验证**：一个实测托管宿主和明确 HOLD/回退政策；不保证持续可用、其他宿主或所有故障下的实跑回退。 |

G0/G1 仍按 [P206 技术审查](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-206-scoped-g0g1-exit-review.json)、P207 的既有范围，不扩大其结论。新私有数据、其他宿主、新权限、发布仍需另行授权。V1 个人候选与本结论独立。

## 2. G2 研究结论

| 清单 | 收敛状态 |
|---|---|
| M 测量 | PARTIAL：实际外部事件、交接/回读、独评、失败、局部墙钟均有记录；完整可比关键路径、原生收费及 Owner 主动分钟缺失。 |
| A 确定性工具增强 | **机制可行、增益未证**：精确适用范围可保留为可选；[P246](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-246-active-a-two-stage-native-engineering-results.json) 原生新席两阶段实际调用，第二阶段两组 11/11；第一阶段 A 8/9、对照9/9 且事后澄清，不能作匹配收益。[P276](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-276-qualified-method-navigation.json) 真实只读类方法导航；不是能力提升本身。 |
| B 精选状态接续 | **机制可行、增益未证**：[P250](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-250-b1-actual-selected-state-substitution-and-metering.json) 一次真实两阶段接续，选定自身前态 6809B，控制报告唯一前态11425B；身份核对但读取行为为席位报告。观察到第二阶段约77.27s 对50.55s，非全成本、更非普遍速度因果效应。 |
| AB 组合 | OPEN：没有多个独立新真实任务上可用的合格四臂比较；组合优于最佳单轨没有证据，不主动默认组合。 |
| C 成本 | **原生 Dot UNKNOWN**；API 补充有真实 usage、有限供应商服务费聚合；非原生账单或单位合格全成本。 |
| D 预注册与确认 | [P254](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-254-black-box-capability-measurement-protocol.md) 方法、设计及部分仪器已实现，正式样本/阈值及完整独立条件未满足。当前四个前瞻普通工程观察不是随机对照，未达到确认性样本。 |

### 关键实证与负面结果

- [P126](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-126-real-four-arm-metering-and-independent-quality.json) 单合成任务四组全部 6/6，结果字节一致，A/B/AB 对比基线估算供应商成本 +20.86%/+65.33%/+23.26%。固定顺序、质量天花板及缓存混杂；这是该例不支持加工具默认收益的真实负面观察，不证明普遍劣势。[P127](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-127-exact-coverage-replay-and-baseline-decision.json) 精确离线去冗余后也未体现默认优势。
- [P147](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-147-real-long-prospective-result.json) 真实长程两席未交完整实现，32 项预定测试未运行（不是 32 项测试失败）。[P153 盲评](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-153-independent-grade-result.json) 基线 TRACE HOLD、处理席缺 CLI，未取得合格对照，单位成功全成本未定义。不得把仪器缺陷与模型能力混淆。
- [P176](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-176-actual-reader-recovery-quality-and-meter.json) 合成规划两组各 0/4；[P178](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-178-actual-first-failure-diagnostics.json) 精确诊断六项预算超出、两项报告总量不符（第一失败分类）。处理组估算费虽下降，零合格产出不是收益。[P179](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-179-calculation-route.json) 与 [P182](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-182-method-transfer.json) 证明严格有限型决策可由确定性计算复用；[P187](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-187-real-decision-method-applicability.json) 已实证该固定计算方法不适用于缺真实量化条件的战略选题。
- [P218](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-218-actual-native-four-arm-source-free-witness-results.json) 原生四组局部可行性均 8/8，时间边界非全成本，A/B/AB 没有实质收益确认；P246/P250 是有价值的机制实测而非确认性增益。
- [P282](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-282-actual-paid-pair-block-hold.json) 13 次有计量的基线请求，运行器回执 UNKNOWN，A 未启动；保留失败。[P286](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-286-actual-corrected-real-pair-hold.json) 修正性同题重做，30 次请求均有计量，1,036,189 tokens、峰值估算 ¥2.0828106，实际账单未核实；两席所有四份实现源均未改，基线有部分回归草稿、A 无新增测试、两席无合格交付。A 失败尝试消耗较低不代表合格产出更省。[P287](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-287-observed-edit-contract-feedback-repair.json) 编辑反馈修复 24/24 本地回归，真实模型采用及收益仍未知；不重跑同题。
- [P269](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-269-actual-provider-charge-reconciliation.json) P267 的3次 synthetic Pro 调用匹配供应商报告小时聚合服务费 ¥0.0121596；[P271](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-271-retrospective-provider-charge-reconciliation.json) 四个历史 Flash 小时聚合268次请求、3,407,482 tokens、¥1.38865932。范围匹配不等于每请求分摊、独立现金结算、全项目成本或原生 Dot 收费；未对不相容数据做总计或合并收益。

### D：真实原生 Dot 表现，不冒称能力分数

[P261](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-261-n1-actual-ordinary-projection-and-observation.json) 真实普通工程产出及实际观察；[P262 四任务实际前瞻汇总](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-262-d-task04-forecast-adjudication.json) 是四个选定的普通工程任务，3 个在900秒内独立 scoped GO、1 个终止 HOLD；预先冻结概率的平均 Brier 0.14125，三个成功任务的时间预测区间覆盖1/3，Owner 介入次数预测精确匹配1/4（非实际主动分钟；有一项仅观测到平台审批选择）。不将历史熟悉度、选定样本或外部墙钟误当内部模型能力、普遍可靠性或因果收益。当前 P289 审查未在开工前冻结为新工程样本，不计入 D；不补造样本。

## 3. 研发资产的处置决定（不改代码默认配置）

- **保留并可使用**：限定范围真实选择式只读接续；确切版本/摘要、回执、审查、失败/UNKNOWN、复验及拒绝资产；已有普通成熟工具路径作为研究上的默认选择。相关候选工具须有实际新需求、适用性及原权限，不因结项自动授权。
- **按需可选**：A 的固定约束计算/导航等、B 的选定自身旧状态与依赖复核。精确可计算、任务自然适配才调用，否则普通路径。P263 的 AEM 历史兼容修复和派生事实已按专门授权集成到 dev-handoff `4dec7872916dd8e0f78d327b28418a844e80a271`，见 [P263 集成回执](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-263-aem-authorized-integration-receipt.json)（原 STATE/NEXT/AGENTS 不变），不是新产品部署或验收。P262 full-role diff 等独立候选资产不自动合并/发布。
- **不默认采用**：AB 自动组合，通用长提示/历史全量加载，强制主动提醒或新流程。[P188 CCR](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-188-ccr-synthetic-advisory.json) 仅合成验证、认知收益未知；[PACD](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/vision/research/DF-V16-PACD-001.md) 候选思想，历史快照工具可复用，非机制因果验证，未正式启动 V1.6。
- **未解决并保留**：新宿主和项目范围/主体隔离/可选写回、原生任务级费用/Token/cache/完整 Owner 主动负担、独立真实阶段隔离与多新任务定量确认性对照。无需为了关闭研究而消除这些 UNKNOWN；保留测试和失败，未来真实需求、适配、测量条件改善且另行批准才重开。

## 4. 决定与反证

[P288](https://github.com/eleancorleone-png/DistillFlow/blob/36abc7d9a8564eb62110ef225e7ea648d46d1aed/research/v15-local-read-consumer/p0-288-post-negative-task-screen.json) 限定筛选至近期实际开发、既有试验和 V1.6 战略节点，未发现值得重复付费的自然新任务，不是全仓库穷尽证明。此时继续重复旧题或追加测量工具，缺少足以改变决策的预期信息。最强反对结项证据是 P246/P250 的机制可用性及 P286 的工具诊断改善，这说明未来选择性增益仍可能存在，因此保留资产，**不宣布增强假设普遍被否证**。相反，现有证据足以不支持将增益作为无条件默认承诺，并支持非正式发布意义的阶段收敛。

独立三轨复审：PRD/G0/G1 限定范围一致；C/M 仍部分/未知；A/B/AB 证据支持选择性保留但不晋级。汇总独立冷评 9/9/9/9/9/8/10/9 =72/80（仅此次证据审查；非模型能力评分、实现或试验分）。审查用固定树目录索引与相关决定性证据抽查/逐项复核，不称对359个目录条目及每个原始执行环境作全量重验（日志长期可达性与隐藏平台状态未保证）。未新增模型调用/费用、未改权限、PRD、验收或发布。

**收尾提交 Owner 审阅：** 在限定范围继续正常使用已经验证的能力；有自然新工程任务时依 P288 前瞻观察，不制造需求、不为维持轮次数而研究。以后只有新的确切证据能改变结论，才恢复针对性 G2 验证；G2 HOLD，不自动进入 L2/V1.6，不降低标准。将这一研究阶段结项提交 Owner 审阅，不要求 Owner 重新批准已完成的 G0/G1。
