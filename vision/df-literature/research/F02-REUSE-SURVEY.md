# F02 — 成熟技术与既有资产复用调查
2026-12-30。实际回读 V0.2 5f916ef114e102b1bf34c4d74df201bdafbef17f 与 F01 58908c5d50a95c4edd113a52d52cc2f462a2618c。
## 外部源码与许可
- Mesa v3.3.1: https://github.com/mesa/mesa/blob/v3.3.1/mesa/agent.py ; LICENSE 同标签 Apache-2.0。实际读取 Agent、create_agents、AgentSet、select 接口及随机源。主体ID仅模型实例内唯一，跨世界线身份需适配。优先复用主体模拟基础，不自行造调度框架。官方README确认Mesa 3稳定系列、4开发中；未安装测试。
- River: https://github.com/online-ml/river/blob/main/river/linear_model/log_reg.py ; LICENSE BSD-3-Clause，实际读取。单样本/批量概率预测、增量学习候选。以真实反馈拟合读者偏好；文学特征、异构读者参数与真实校准需自建。未固定版本或运行。
- Ink: https://github.com/inkle/ink/blob/master/ink-engine-runtime/Story.cs ; LICENSE.txt MIT，实际读取默认分支文件。currentChoices、variablesState、state、事件回调、多流；适合已有分支叙事执行，不是自主世界演化。参考机制，暂缓完整C#运行时。未固定版本或运行。
- 许可均为宽松型，分发时保留适用版权及许可声明，Apache另注意NOTICE及修改说明。未审计传递依赖；不新增本项目许可证。
## 内部资产
实际读取 DistillFlow vision-archive:vision/inspiration-vault/DF-INSPIRATION-VAULT.md 的相关段落。思想异质性、组合创新、知识供给、模型资源调度为可复用设计资产，但该库明确是capture_only，不能冒称已实现。https://github.com/eleancorleone-png/DistillFlow/blob/vision-archive/vision/inspiration-vault/DF-INSPIRATION-VAULT.md
实际读取 DF-FR 固定提交 e4b2b5b3512ae13e6630db03db212f9abdb5c875 的 research/knowledge-autotransfer-20261230/FINAL-SOURCE-COVERAGE.md。234项中222完成来源审查及形式化；230组件中3 declared executable、104 HOLD、123 evidence-only。R3有限合成生成反馈子代；R4身份解析；共享Writer仅内存SQLite，300合成主体/6分片；原机离线，native bridge仅内存。不能将这些当作成熟部署或文学能力。可参考知识来源绑定、候选生成/反馈、身份管理、批量任务及事务写入；金融公式、资格门槛、市场数据与零LLM约束不迁移。未读取这些组件的实际源码，代码复用资格待定。
## 决策矩阵
直接复用候选：Mesa主体集合与调度、River增量偏好学习、通用数据库与版本记录。
轻量改造候选：DF-FR知识资产来源/身份、候选反馈、任务与事务机制；DistillFlow认知资产及按需供给设计；Ink分支状态思想。内部实际源码与许可尚待核查。
必须自行建立：虚构世界规律、跨分支身份与因果状态、人物认知与成长、事件到文学素材转换、真实读者反馈特征、作品Skills及人机记忆供给。模型与人工参与为正常路径。
## 下一步
不选定最终架构。以一个非正式虚构世界开展最小人机创作任务，比较直接模型创作与程序辅助；优先补齐内部实际源码核验、版本固定与依赖兼容。测量个人时间、认知负担、操作、素材价值；不以合成测试代替文学质量。无额外科研系列。
## 边界
本轮完成限定源码、许可及内部归档调查，非完整代码审计。未安装、集成、运行实验、独立冷复审或验证减负。Anansi、Re3、DOC等沿用F01证据，未进行F02源码许可核验。内部资产仅归档级证据，未证明直接代码复用。未修改PRD、既有工程或许可证。
