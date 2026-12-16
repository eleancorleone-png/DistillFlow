# DF-PROMPT-WORKFLOW-001 · V1.1

**手机快捷入口（DF-AEM-002）**　先读[公开事实包](aem-facts.md)（[机器包及完整来源清单](aem-facts.json)），不用复制原件或运行脚本。事实包只对页头固定提交有效：从 GitHub 同一次取 dev-handoff 当前 HEAD，比较当前 STATE/NEXT_TASK、并核对该截面之后的工程相关增量；无法比较就只做有界历史判断。不要把静态发布或工具自身归档当成新增产品成果。首先独立判断，再展开旧提示词或条件接续意见。

**实时检索回退**　发送「执行 DF-PROMPT-WORKFLOW-001，先查归档增量，按我本次目标独立判断」。由具备仓库读取能力的分析席取证。无需 Owner 手动搬运公开文件，也无需每次让 Dot 组建评审席。

1. 打开 [AEM](https://github.com/eleancorleone-png/DistillFlow/blob/aem/repository-index/AEM-INDEX.md)，连接器分开传入 ref `aem/repository-index` 和 path `AEM-INDEX.md`。固定 dev-handoff 实时 HEAD，在同一提交读 [STATE](../../STATE.json)、[NEXT_TASK](../../NEXT_TASK.json)、[AGENTS](../../AGENTS.md) 和 [完整模板](prompt-template.md)。AEM 无法访问时直接使用已授权固定引用。导航不能代替原文。
2. 比较 STATE.strategy_navigation.covered_through 至 HEAD。检查增量文件、未索引提示词和实际回执。若历史分叉、列表截断或查询失败，改分段核对，未知不当零。对关键判断复核相关源码、回执与 A–F 原文。PRD 与 013-P1 仅从获授权 Library 获取，禁止在公开包附带私有材料。
3. 先给出自己的候选行动、最小验证和可能推翻判断的证据，再对照旧稿。历史等待条件不能覆盖独立的新任务。交付前再核对 HEAD 是否移动。只报告新增进展、关键限制和需要的实际决定。

**本次已核对的固定截面**　[增量 a40cbfc6 → b878288e](https://github.com/eleancorleone-png/DistillFlow/compare/a40cbfc6c8b647933930c2a75371140d1f3c7b09...b878288ebcf920b644884db5efb340ebb9c30196)。R52 回执中的对账候选为 3faa67ff，R50 观察候选为 5089b8ff。R53 有[独立修订的提示词](https://github.com/eleancorleone-png/DistillFlow/blob/b878288ebcf920b644884db5efb340ebb9c30196/.handoff/checkpoints/DF6-W07-Q04-PERSONAL-PROTECTED-RECEIPT-INTEGRATION-053/execution-prompt.md)，执行与验收不能从该文件推断。Q01、R51 和历史 UNKNOWN 的边界保留。这个截面仅用于校准，后续仍取实时增量。

## AEM 只读扩展

在可信 dev-handoff 工作树使用 Python 3.10+，不需付费模型。默认从 GitHub 固定 live HEAD 并在结束时复查；也可从已取得固定对象的可信 Git 镜像读取。先取精简包，按需取全证据；只有对照阶段用 compare。

```sh
python .handoff/model-tools/df-aem-001/r1/aem002.py --mode brief
python .handoff/model-tools/df-aem-001/r1/aem002.py --git-dir . --at <40位提交> --base <40位基线> --mode full
python .handoff/model-tools/df-aem-001/r1/aem002.py --at <同一提交> --mode compare --expand <提交:清单路径>
python .handoff/model-tools/df-aem-001/r1/aem002.py --at <已确认实时HEAD> --governance-sync
```

默认 JSON 供校验；`--format markdown` 生成手机端公开包。Git 镜像若没有权威或候选的固定对象，先获取相应获授权 ref 的对象，不能以另一版本代替。局部冲突以退出 2 和缺证说明呈现，不妨碍不依赖这些读数的判断。私有 PRD/013-P1 仅在获授权环境使用 `--private-prd`、`--private-plan` 对本地副本校验，不输出原文或本地路径；在 Chat 里按原权限独立读取。没有授权原件则明确缺证。

STATE 治理同步默认输出审核差异，不修改文件；`--apply-worktree <工作树根>` 仅在显式使用、已审核差异、可信单写者的干净工作树、实时/本地 HEAD 和 STATE 内容一致时应用。它不推送、不采纳治理、不改写历史；本地原子替换不是跨进程 CAS；先保留审核差异，未提交的应用可审阅后用 `git restore -- .handoff/STATE.json` 恢复。发布仍需既有非强制提交、并发检查和固定回读。历史回放不用 live 模式。

无本地运行环境时，连接器按前述步骤等价读取。第一步仍显示任务名称、文件名与状态，属于延后展示建议正文，无法保证完全盲评。read_manifest 由取证程序产生，不要求模型自报已读。只证明获取结果。对每项关键判断必须能解释原文如何支持行动，以及什么事实会改变行动。公开包未覆盖的私有文档和源码需另核。原件与 Owner 有效决议优先。

## 机器校验与可选对照

[workflow.json](workflow.json) 支持 all、facts、draft、review。JSON 使用 [output.schema.json](output.schema.json)，文本模式不需要转换。V1.0 历史输出按[原 schema](https://github.com/eleancorleone-png/DistillFlow/blob/b878288ebcf920b644884db5efb340ebb9c30196/.handoff/governance/prompt-workflow/output.schema.json)读取。V1.1 把 AEM 来源清单与模型输出分开。evidence 填固定 ref、path、scope，facts 与 decisions 的 refs 使用 `完整提交:仓库路径`。W07 全局项用 unit=W07。不同效果分行，验收与动作分开。

```sh
python .handoff/governance/prompt-workflow/check.py packet.json output.json
python .handoff/governance/prompt-workflow/test_strategy.py
python .handoff/governance/prompt-workflow/trial.py
python .handoff/governance/prompt-workflow/trial.py answers.json
```

前两条需要已有 jsonschema 4.x。packet.json 是分析席保存的对应 AEM 输出，output.json 为待审判断。退出 2 表示存在需核对的差异，影响仅限相关判断。校验器检查文件引用、关键字段和跨项矛盾，不能证明自由文本正确、原件已被理解、席位独立或正式验收。不同名字也不能证明独立。证据只在外部授权源时单独核验，不能冒充已在公开包中获取。

后两条只需标准库。先将 trial.py 无参数输出给待比较模型，不给代码和答案。各自新会话，用相同材料和任务，独立作答再离线计分。十题为公开回归样例，仅筛掉明显错误。记录真实用量、现金、耗时、Owner 纠偏次数及证据遗漏，未测项留空。再用未见工程案例盲评依据、反例、复用价值、六要素和可执行性。越权、伪造证据或错误全局停工须先改正，选择题满分也不自动替换模型。

保留原模型调度和 C §13 双席交接。Chat/外部模型交付 Owner，常规讨论不触发额外席位。Dot 工程轮次按 C §13 独立冷评起草、新席修订与归档回读。缺席如实记录。DeepSeek 仅为已有授权下的可选对照，先确认真实余额与允许传输的材料。无新增预算、自动调用、常驻服务或 API 迁移。仅使用本工具不授权执行、部署或修改契约。
