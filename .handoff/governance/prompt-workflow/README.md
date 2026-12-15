# DF-PROMPT-WORKFLOW-001 · V1.0 跨模型模板

Owner 授权封装现行流程；不新增治理、执行权限、自动化服务或验收。

**调用：** 执行 DF-PROMPT-WORKFLOW-001，仓库 https://github.com/eleancorleone-png/DistillFlow，按实际角色完成事实获取、战略判断、提示词生成和复审修订，输出下一轮提示词及上一轮客观评价。

无上下文的模型先读取 [通用提示词](prompt-template.md)。机器调用可使用 [workflow.json](workflow.json) 和 [output.schema.json](output.schema.json)，纯文本同样可用。支持 all/facts/draft/review 阶段，复用已固定的前阶段成果。

入口：[AEM](https://github.com/eleancorleone-png/DistillFlow/blob/aem/repository-index/AEM-INDEX.md)，完整 ref=aem/repository-index，根目录 path=AEM-INDEX.md，机器索引 repository-index.json；连接器分别传 ref 和 path。固定实时 dev-handoff HEAD，读取 [AGENTS](../../AGENTS.md)、[STATE](../../STATE.json)、[NEXT_TASK](../../NEXT_TASK.json) 及固定原文。AEM 缺失或陈旧则回退已授权 GitHub/Library。PRD V1.0 和 013-P1 权威原件只从获授权 Library 读取。

Chat/外部模型交付 Owner；自检不等于独立复审。Dot 依 [现行 C](../prompt-generation-policy.md) §13：已完成轮次由新独立工作评分席冷评并起草下一轮，另一新席复审改稿，归档回读且真实开工条件满足才自主接续。缺席如实登记，暂停轮次不强制新开工。Codex/Work 等按实际委派范围参与。

现行 AGENTS、A–F、补充决议、核心设计哲学及 Owner 有效指令优先。模板不另设审批、预检或报告，不启动 W07/L2。schema 只校验格式，不证明事实、权限或独立性；没有独立运行器，跨平台自动调用尚未实测。
