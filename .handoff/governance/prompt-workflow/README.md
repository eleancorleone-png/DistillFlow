# DF-PROMPT-WORKFLOW-001 · V1.1

**手机快捷入口（DF-AEM-002-R2）**　先读[公开事实包](aem-facts.md)（[机器包及完整来源清单](aem-facts.json) · [覆盖及摘要清单](aem-facts-meta.json)），不用复制原件或运行脚本。事实包只对页头固定提交有效：从 GitHub 同一次取 dev-handoff 当前 HEAD，比较当前 STATE/NEXT_TASK、并核对该截面之后的工程相关增量；无法比较就只做有界历史判断。不要把静态发布或工具自身归档当成新增产品成果。首先独立判断，再展开旧提示词或条件接续意见。

**实时检索回退**　发送「执行 DF-PROMPT-WORKFLOW-001，先查归档增量，按我本次目标独立判断」。由具备仓库读取能力的分析席取证。无需 Owner 手动搬运公开文件，也无需每次让 Dot 组建评审席。

1. 打开 [AEM](https://github.com/eleancorleone-png/DistillFlow/blob/aem/repository-index/AEM-INDEX.md)，连接器分开传入 ref `aem/repository-index` 和 path `AEM-INDEX.md`。固定 dev-handoff 实时 HEAD，在同一提交读 [STATE](../../STATE.json)、[NEXT_TASK](../../NEXT_TASK.json)、[AGENTS](../../AGENTS.md) 和 [完整模板](prompt-template.md)。AEM 无法访问时直接使用已授权固定引用。导航不能代替原文。
2. 比较 STATE.strategy_navigation.covered_through 至 HEAD。检查增量文件、未索引提示词和实际回执。若历史分叉、列表截断或查询失败，改分段核对，未知不当零。对关键判断复核相关源码、回执与 A–F 原文。PRD 与 013-P1 仅从获授权 Library 获取，禁止在公开包附带私有材料。
3. 先给出自己的候选行动、最小验证和可能推翻判断的证据，再对照旧稿。历史等待条件不能覆盖独立的新任务。交付前再核对 HEAD 是否移动。只报告新增进展、关键限制和需要的实际决定。

**本次已核对的固定截面**　[增量 a40cbfc6 → b878288e](https://github.com/eleancorleone-png/DistillFlow/compare/a40cbfc6c8b647933930c2a75371140d1f3c7b09...b878288ebcf920b644884db5efb340ebb9c30196)。R52 回执中的对账候选为 3faa67ff，R50 观察候选为 5089b8ff。R53 有[独立修订的提示词](https://github.com/eleancorleone-png/DistillFlow/blob/b878288ebcf920b644884db5efb340ebb9c30196/.handoff/checkpoints/DF6-W07-Q04-PERSONAL-PROTECTED-RECEIPT-INTEGRATION-053/execution-prompt.md)，执行与验收不能从该文件推断。Q01、R51 和历史 UNKNOWN 的边界保留。这个截面仅用于校准，后续仍取实时增量。

## 云端优先、原机辅助

按 Owner 2026-12-20 17:54（UTC+08）的[现行环境决议](../DF6-CLOUD-FIRST-ENVIRONMENT-001.md)选环境：云端 Windows/Linux 负责主要研发和常规回归；原机在线、动作已获准且无需 Owner 操作时，可以辅助中间验证、真实环境测试和工程诊断。原机不可用不挡普通研发。照[执行模板 V1.3](prompt-template.md)报告实际环境与证据边界；云端等效须证明同一性质，原机辅助不是正式验收。既有功能、安全、授权和工作包依赖不变。

历史定位：2026-12-17 06:21 的[云端全线接续](../../checkpoints/DF6-W07-V1-CLOUD-INTEGRATION-002/owner-cloud-scope.md)仍用于解释当时工程范围和回执，不把历史地点限定用于阻挡已授权的后续原机辅助验证，也不恢复 R51 原机部署。

## 实际使用 DistillFlow 与反馈（Owner，2026-12-22 UTC+08）

适用时优先用已经证实可用、在任务授权内的 DistillFlow 能力做工程接续、读固定版本或复用方法。未接通、不适用、失败或权限不足时，照常走现有已授权路径，不重复预检，不把模拟、手工转交或仅能看到工具当成真实使用。

只把影响实际任务的摩擦写进原回执：哪一步受阻、补了什么人工或返工、有什么证据、建议怎么改。V1 实缺陷按现行 V1 范围处理；体验或下一阶段增强先进入对应 V1.5 草案或待办。下一件相似真实任务复核是否确实省掉该步，计入使用、复核和维护成本。仅有一次轻微不便可先记录，不要求每轮写建议或修改。这个规则不新增审批、工具权限、环境要求或验收门。[现行生成与交付写法](prompt-template.md)。

## 阶段六工作包与能力放行

先读 [条款 G](../stage-six-capability-progression-and-deadlock-policy.md) 和 [013-P2 版本化增量](../../checkpoints/DF6-V1-CLOUD-PRODUCT-UNBLOCK-005/013-P2.md)。013-P2 保留固定历史原文；地点选择取 [现行环境决议](../DF6-CLOUD-FIRST-ENVIRONMENT-001.md)，机器定位入口为 workflow.json 的 `live.environment_policy`。真实授权和正式证据没有自动改变。此前工作包正式关闭不能自动阻止仅需要已满足接口的开发；具体任务以实时同提交 STATE/NEXT_TASK 和计划中的四类放行为准。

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

## 日常归档的自动准备

[自动准备 workflow](../../../.github/workflows/aem-archive-prepare.yml) 在本仓 dev-handoff 的常规工程归档触发。托管 Runner 无写权限，只从当前固定归档调用既有工具和输出三份受限公开字节、摘要及 Git blob 标识。归档者同轮核对固定源和作业，使用已授权的非强制 CAS 写入恰好三份派生文件，回读比对字节；不给 Runner 写权限，也不需要 Owner 手工运行。生成产物文件单独变更不触发自循环。任何源移动、历史/治理冲突或漏帧均不前移事实覆盖；恢复须核对新的工程截面。独立来源和正式放行不来自本流程。

## DF-AEM-002-R1：归档时刷新，不另设监听器

在已授权的工程归档流程中，先固定实质归档提交 `SOURCE`，核对远端预期父提交与固定的已审查工具版本 `TOOL`，再调用已有包生成器的刷新步骤。它只生成三个公开制品及其摘要，不推送、不开工、不批准任何实验。开始时尚无发布清单时，以曾核实事实包的覆盖提交引导 `--bootstrap-base`；之后沿已验摘要的覆盖基线做增量。公开入口不用改链接。纯派生事实包提交通过摘要及范围核验后不会再触发刷新；没有独立后台 watcher，绕开归档步骤的直接 push 会显示覆盖差异。

```sh
python .handoff/model-tools/df-aem-001/r1/aem002_refresh.py prepare --git-dir .   --expected-head <REMOTE> --source <SOURCE> --tool <TOOL>
python .handoff/model-tools/df-aem-001/r1/aem002_refresh.py freshness --git-dir .
```

`READY_TO_ARCHIVE` 只允许把 `files` 置于固定 SOURCE 的直接子提交，按既有 GitHub 非强制 CAS 写入并逐文件固定回读。若为 `GOVERNANCE_SYNC_REQUIRED`，只允许核对并应用明确的当前 C/F 镜像差异，先固定新 STATE，再重做事实包；未知权威、冲突或并发前移时保留上一有效版本，绝不通过前移基线掩盖缺证。发布提交由清单文件 Git 历史解析，不把其自身写进正文。手机先看固定覆盖和 live HEAD 的区别。

完整模式根据文档角色展开 A–F、适用契约与必要源码。有相同正文只输出一份；JSON 的 `original_aliases` 保留每个实读来源。旧提示词和条件接续在 compare 阶段才显示；未知角色不能自行当权威。`diagnostics` 的路径、判断与效果范围只影响相应结论；缺证不冻结无关工作，治理镜像漂移也不等于权威冲突。

交接输出的 `task_id` 指当前任务；`evaluation.task_id/refs` 单独绑定历史评价；如提出新的 `next.task_id`，填写与当前工作的 `relation`，继续项给 `based_on_task_id`，独立项给 `scope_id/effect/refs`。正式接受、运行、部署、资格都不是任务名别名，结构检查不自行证明有效决议。若确实缺少权威的效果证据，在机械输出保持未核实，由真实证据与人员审查决定。


## R2：授权核验、待对账继承、独立评价事实

- `authority_checks` 区分 Owner 原始决定、后续证据与当前投影。与同截点的适用范围、登记和回执矛盾时相应投影为 HOLD，刷新保留上一有效包。授权档案一致不等于得到新授权、部署或验收。
- `receipt_continuity.pending` 继承未对账回执的任务、固定来源、路径和 SHA-256。覆盖推进、纯发布提交、重命名、删除或改写均不是解除依据。历史对象保留其原截止语义；实时重采会保留发布时已确认的未对账关系。配对、固定且内容相符的登记可以解除发现层待对账，不会自动关闭产品验收。具体路径与证据见同轮工程回执。
- 精简包只补当轮客观工作事实。完整包附适用的前两轮归档事实、SHA-256 及必要原件。机器包与 Markdown 均区分归档自述和独立复验；不把缺失写成零。混合客观事实与建议的原件在独立阶段可呈现带固定摘要的事实节选；原样展开与旧评分、建议只用 `--mode compare --expand REF:PATH`，不能把节选当全文。档案不代替模型按条款 A 独立评分。

<a id="round-sync"></a>
## 轮末交接

仓库根目录、Python 3.11+、可信隔离的完整 Git 工作树。下文 handoff.py 代表 .handoff/governance/prompt-workflow/handoff.py。REF、SOURCE、HEAD 用完整提交号，路径从仓库根开始。由 Dot 按 C §13 组织，复用本目录模板、工作流及 check.py 的策略核查。

1. 固定工程结果，按真实分支、作业独立回读。新席在隔离上下文接收 python handoff.py brief REF RECEIPT 输出，先直读原件，再读回执、历史及旧建议。缺证、已见执行者结论或身份及轮换无法验证时明记影响。Dot 自评单存，不送作冷审输入。按 A 记录八维与依据、分歧与处置。
2. 冷评席比较实际产品增量、依赖、成本、已有失败、可验证性和反证，按价值排列候选，给出整稿或等待条件。另一新席重新读原件、核对权限与停机条件，独立修订完整定稿，首行独立列出 task_id。缺复审时保留草稿，不填定稿。平台分席与独立读取证据仅归档安全定位，不提交私人会话。
3. 同一 checkpoint 保存轮末决定，字段参照 [137 回顾样例](../../checkpoints/DF-WORKFLOW-CLOSURE-001/decision.json)。history 指定成对索引，current_task 自动读取本轮回执。dependencies 为回读依据键，未满足的依赖写 blockers。已出现的实验不重选，例外仅限另有增量的 new_offline_diagnosis，严禁重放。使用平台唯一席位标识，缺席用 null。评价、原始材料、两稿、改稿说明与决定固定为 SOURCE。缺证仍归档真实 HOLD。
   platform_evidence 只引用公开安全的 JSON。记录 task_id、receipt_sha256，并为 self、cold、review 逐席列出 seat、session、source_locator 和原评价 sha256。两独立席须有 direct_originals、fresh_context 真值，cold 另有 saw_self_evaluation 假值及 draft_sha256，review 另有 final_sha256。严格路径须由可回读的独立记录支撑上述事实；不强制唯一厂商格式，但替代证据必须核实同一事实、权限及来源，不能由执行者自述代替。普通合成研发经独立复审核对范围后，可在候选记录显式写入 `review_admission`（含 profile、任务 ID、合成数据和允许副作用、复审席及两份固定摘要；见 139 样例）；仅限纯诊断或合成离线研发，在既有授权内。平台隔离未知时仍记 UNVERIFIED，不再单独挡住普通研发；缺复审、来源/范围不明、真实授权及验收要求不变。
4. 运行 python handoff.py sync SOURCE DECISION。只写干净的本地双文件，重复相同输入无变化。异常先比对 Git 与 .pending，未确认不得重试。双文件一起提交，执行 python handoff.py check HEAD。按 AEM prepare 针对固定快照生成三个派生文件，核验后在授权目标以原远端为期望父提交、非强推一次发布整条链。读回分支、父链、文件哈希及 freshness。失败保留本地证据并标 archive_pending，不覆盖旧包。
5. Dot 执行 python handoff.py resume HEAD。脚本检查正式 dev-handoff、覆盖和工作分支，再提供接续稿。须另核验实际不同复审者、直接读原件、定稿范围、现行授权、成本及在途工作；只有需声称平台隔离或满足严格凭证要求时，才须额外独立核验该项。脚本不认证平台身份或触发作业。条件满足时 Dot 在已有会话按定稿直接执行。平台不能开新会话则保留定稿和缺项。仅有首个可回读工程动作才登记开工。当前实现只投影轮末状态。
