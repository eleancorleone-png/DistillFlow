# DistillFlow 全局开放式自我批判与竞争审查（2026-12-24）
状态：独立研究定稿；不改变现行 PRD、权限、预算、正式架构或验收。无新增付费实验、真实交易或公开发布。

## 0. 核心判决

**如果今天重新开始，我不会按当前方式建设 DistillFlow。** 我会保留原生 Dot 的可用性，把成熟执行宿主、源码控制、确定性计算、可恢复工作流、标准评估分别交给成熟工具；然后用一层尽可能薄、宿主无关、用户可拥有的科研资产与证据策略连接它们。现有初号机不应默认作为将来每一次工作必须经过的“总能力系统”。

当前 DistillFlow 确实形成了可复用的工程资产和部分可靠机制；不存在证据支持当前组合系统已带来**普遍智能增强**或比「原生模型+成熟工具」更快、更省。已证明的是局部可运行、确定性核验、交接/恢复、特定复用；G2 仍为 NOT_ESTABLISHED/HOLD。不能据此宣告无价值，也不能用集成数量证明净价值。保留历史成果不等于保留其全部代码为运行依赖。

本审查四个独立研究席：A 当前源码与实际集成；B DF-FR 真实行为与反事实；C 当前外部技术与可继承性；D 反向重构与可证伪实验。主控交叉检查固定回执、实际云端工具工作、官方外部资料，对结论作独立综合。A实际读002–044相关回执及027/030/036源码；B恢复FR001–039共36/39回执组（006、008、023确切入口未找到）；C/D联网核查上游官方文档/源码和固定回执。非全仓逐行审计；没有运行新的匹配模型实验，未检查所有上游版本许可证/总拥有成本，不能宣称竞品已实测胜出。

## 1. 初号机的实际架构：优秀组件存在，不等于其核心能力已接到 Dot

|组件|证据成立|尚未成立、风险与行动|
|---|---|---|
|Git、SQLite|固定工程记录、完整性、备份与本地恢复|继续直接使用；不必在每轮重写一套哈希、读取和备份框架。哈希不是内容真实性、授权或异域保管|
|MCP|005两个本地协议工具；027限定工作台入口|配置登记不等于真实普通 Chat/Codex 接入；工具能力来自固定本地程序，MCP自身只负责协议。029宿主启动失败，0实际原生工具/模型调用|
|LangGraph|015B同一宿主的两步检查点恢复|未证明驱动 Dot 的全局自主接续、调度或真实多日运行；单选宿主时吸收其完整状态模型，不必包在固定演示命令里|
|Inspect AI|013A 版本0.3.298、80 wheel、9个实际离线样本，无模型；014B四标签readiness|未把真实工程模型评估作为默认生产力测量。先用官方 scorer/log/真实代理 sandbox，而不是额外建立主观评分层|
|Agent Skills、发现|人工使用固定技能，038/039合法开源/论文元数据检索部分成功，044角色选择组件实际被FR017使用|仍非普适自动发现、持续择优/生命周期；不用加一个大型框架就能做到定向技能复用|
|统一交付|本地核心可执行，分次恢复通过|032/033独立统一交付 HOLD，034 Git hash-object+SQLite备份恢复确实成功；安全、物理权限、宿主资格及可维护性仍需区别处理|

A席实际源码证据（固定文件指纹）：COMB027 bridge.py SHA256 1b1a7d4ac47c57ca82c218813618abe3e78967481006dc5b58e8842a70c94397；core/memory.py 9c7427f54031aa90eee80ca7c849dfc74d524ecdb533396c9607ac46c25fff1c；storage.py 51b888a785c0ef008a64931d81d519f9d6c8cc6b0ce95ee7a527a5e4610afe18；COMB030 select_use.py e8f7eac67de26fd459582bb2a0c19ae1ff42c5977fde2a4cff0dd9660e0a0621。memory.authority 限定仓库、DF-COMB特定回执路径或三个Owner文件、20条/每条65536B；load 全链校验。bridge 固定profile、两工具、八能力ID、每次核验pins再启子进程，有工作量却非自动发现与调度。030固定through026、4来源、28依赖、175文件哈希，调用前后遍历。安全边界是有限合约，不是完整OS隔离。源码部分safe/read_bytes检查不能泛化为强文件身份；capture后判断长度也不是实际内存上限。025旧MCP不能读当前输入，026新增字段兼容，027重新桥接，035再处理历史特例，均是可观察维护负担。018独立消费者简单直接回退0.232s，完整工作台安装1.548s/运行4.417s/重开0.087s/调用0.227s，非匹配端到端性能对照，但其自身建议简单固定读取使用普通CLI。

回执定位（固定 blob 指纹，分支链接方便阅读）：[018](https://github.com/eleancorleone-png/DistillFlow/blob/vision-archive/research/full-capability-composition/DF-COMB-018-receipt.json) 3ff80e0ddd11dab5d34a4606d32b53a0adadc1da；[025](https://github.com/eleancorleone-png/DistillFlow/blob/vision-archive/research/full-capability-composition/DF-COMB-025-receipt.json) 12eb405d18380806cc3ece0691b0d46ffc6ae121；[026](https://github.com/eleancorleone-png/DistillFlow/blob/vision-archive/research/full-capability-composition/DF-COMB-026-receipt.json) 5dfb9f036238f91a4666724f0e75515a73bf538f；[027](https://github.com/eleancorleone-png/DistillFlow/blob/vision-archive/research/full-capability-composition/DF-COMB-027-receipt.json) d27f9e1fa3586320ce258e77a72f8076fd4bc732；[029](https://github.com/eleancorleone-png/DistillFlow/blob/vision-archive/research/full-capability-composition/DF-COMB-029-receipt.json) ca9720108c855050beeee87fbc0bb331ec116d91；[034](https://github.com/eleancorleone-png/DistillFlow/blob/vision-archive/research/full-capability-composition/DF-COMB-034-receipt.json) 3b2805fe9de1ecd7c55ad9ddd07caad93289ac7b；[035](https://github.com/eleancorleone-png/DistillFlow/blob/vision-archive/research/full-capability-composition/DF-COMB-035-receipt.json) e8f25f185d29731d349bd3a8f20c7339d6acfdfc；[044](https://github.com/eleancorleone-png/DistillFlow/blob/vision-archive/research/full-capability-composition/DF-COMB-044-receipt.json) 085c6414cf6c82372122d89b3a6fa7ebaf8c396d。补充[006](https://github.com/eleancorleone-png/DistillFlow/blob/2ba5586fe2683fa4273d77b3ed39ac344dd4b49a/research/full-capability-composition/DF-COMB-006-receipt.json)与[021](https://github.com/eleancorleone-png/DistillFlow/blob/87040bbe08e8111839e1fe4b3a714c7f766480a3/research/full-capability-composition/DF-COMB-021-receipt.json)。021/022后安全版本更新资产仍有使用价值；不能把旧漏洞或旧失败视为所有新版终态。

## 2. DF-FR实际研发：没有DistillFlow，能不能做得更好？

能否完成？**高度可信能完成同类工程**，因为核心能力来自原生模型、GitHub、Python和专业组件，而不是唯一的DistillFlow服务。能否更快/更便宜？未知，缺少同任务、同模型、同预算的实测对照。我认为应该优先挑战这一反事实，而非继续扩大名义能力。

|实际结果|贡献归因与反证|
|---|---|
|FR005 16个微小样本串行0.331s、四并发0.781s|并发曾慢约2.36倍；不可用框架存在推断性能|
|FR018/019 47子进程调用，24.573s主控、33.226s冷评；FR021对照从23.354s到1.753s，13.32倍|显著改进来自普通持久工作进程，完全可直接用进程池/长寿命worker；不能归因模型变聪明|
|FR030首次5/124完成即停止；FR031准确诊断显示相同价位流动性已消耗；FR032修复后124全过，原生总批10.415s，八匹配样本四并发3.33倍|实际严谨性有效；核心来自NautilusTrader的撮合语义及独立账本，保留领域方法，不将局部结果称作G2|
|FR033在新的实际入口运行132次，语义保持；固定旧对象的新增证据8,690,242B→62,706B逐字节恢复|真实存储节约99.278%（仅新增字节，不是总量/Token/时间收益）；普通内容寻址、Git/DVC也可实现，应以它们为竞争基线|
|FR034演化，等规模11对11保留集Hamming 6894→6538 /12650（54.50%→51.68%），类别7→7、动态7→7|实际程序演化，**没有增益**；DEAP执行交叉/变异，DistillFlow并无已证实的新科研能力。FR035再把16候选×2已评价场景32例接入，真实虚拟账本，但非新未见泛化|
|FR037私有v5静态结果124+32+63条谱系，18项控制、mock DOM；真正浏览器/手机UNKNOWN|项目可观察性有用，Site/HTML/JS成熟工具和确定性投影完成；不是智能增强|
|FR020/024/026/027/028/029/036/038/039原机数据链至少9轮|真实导入0请求，原机资格HOLD。FR036分类29过却未启动标准child，FR038 PIN停在执行前，FR039二进制传输实际证实CRLF，原生kind20直接发现Win32 error24。关键工程顺序应该先观察同一组合的真实宿主、ABI、字节传输、失败原因，再准备账户和大型载荷。FR039的独立云端证据不能倒推FR029或者FR036历史根因。现有安全条件不能因效率而降低|

固定证据：[FR032](https://github.com/eleancorleone-png/DistillFlow/blob/cfd217cdd31624bc17f89645895e6fa1f31c5218/research/financial-lab/DF-FR-032-receipt.json)、[FR033](https://github.com/eleancorleone-png/DistillFlow/blob/9cc34aa763c154d3555b08a52d64c91430bd84b0/research/financial-lab/DF-FR-033-receipt.json)、[FR034](https://github.com/eleancorleone-png/DistillFlow/blob/3283db28d84f9302a2851163c787b39fad540639/research/financial-lab/DF-FR-034-receipt.json)、[FR035](https://github.com/eleancorleone-png/DistillFlow/blob/64eb133a0ed7ce9b626158f547844456f4aa7805/research/financial-lab/DF-FR-035-receipt.json)、[FR036](https://github.com/eleancorleone-png/DistillFlow/blob/1cde58eade599c895d293c982861ff6297ba28a1/research/financial-lab/DF-FR-036-receipt.json)、[FR037](https://github.com/eleancorleone-png/DistillFlow/blob/7c8e987fc0aff935ac4a8a692aa54e626b230f66/research/financial-lab/DF-FR-037-receipt.json)、[FR038](https://github.com/eleancorleone-png/DistillFlow/blob/4581b4fc458195dbc4ead45e660fee28f55e115d/research/financial-lab/DF-FR-038-receipt.json)、[FR039](https://github.com/eleancorleone-png/DistillFlow/blob/531774dafbf989116fb5aad75c5f6ac6f19d0de0/research/financial-lab/DF-FR-039-receipt.json)。

B席恢复36/39回执，36个可取冷评分中位75/80，范围62–77；同期M6/M7/M8和G2并未通过。不是证据造假，而是评价对象偏离用户产品目标。FR015到FR038固定归档墙钟132分25秒，FR024→038 74分08秒，包含并行任务和等待，**不是模型推理或DistillFlow纯开销**。FR029自动HOLD后到用户手工HOLD约24分钟，反映用户参与成本但不构成因果估计。FR009/011有少量合法公开真实读取记录（FR011 1001行、2请求），无真实本地持久导入或全面市场覆盖。不能以合成能力替代真实M6。早期冷评曾发现FR020来源标签泄漏和FR028 Decimal精度问题，独立审查有条件的价值很真实；后来FR032/035冷评独立重算实际回执而不重跑原生，就是更好的方式。

我自己的流程也暴露问题：执行席只读或电脑断开后，我必须重新连接并逐段复制代码文字到正常可写会话，重复核对与转移。这个成本主要来自平台执行环境能力，不是DistillFlow能通过声明一个工作流消除的；真正需要原生、合法、可交换的代码与任务工件，而非更多提示词。另一方面，把每次诊断拆成“独立选题—修订—冻结—提交—冷评—归档—下一轮”也确实增加协调成本；这是可改变的组织设计，不是平台强制。尚无完整遥测能量化占比，不能虚报节省百分比。

### 归因边界
- 原生：模型的推理、子代理调度、对话/工具调用、环境、授权、任务唤醒；平台能提供或限制这些。Dot当前自主接续没有独立证明由DistillFlow调度。
- 第三方：Git/GitHub、SQLite、NautilusTrader、DEAP、NumPy、标准库哈希、进程、HTML/JS、Site承载等执行能力。
- DistillFlow：源绑定、固定证据、部分类型化方法与角色选择、跨任务复用组织；经证据确实有用，但一般可替代，不能自动等同于因果增强。
- 不可衡量：总模型Token、缓存比例、实付推理成本、全局真实时间分解，当前资料不足；明确 UNKNOWN。

## 3. 外部竞争：不是功能表，而是系统选择

|成熟实现|为什么更合理/可以直接吸收什么|不应声称或阻碍|
|---|---|---|
|[Codex开放Harness](https://developers.openai.com/blog/codex-as-a-platform)|exec/SDK/app-server原生threads、turns、events、approval；在有合法宿主时直接复用该完整执行层|不是直接控制Dot内部闭源会话；订阅权益与登录、主机权限不能继承，029仍失败|
|[Claude Code hooks](https://code.claude.com/docs/en/hooks)、[skills](https://code.claude.com/docs/en/features-overview)|生命周期钩子触发止步/完成条件、技能渐进加载、会话恢复。确定性钩子替代反复提示词审核|不能不经授权调用付费模型，Hooks也不能强行在Dot私有生命周期运行|
|[OpenHands SDK](https://github.com/OpenHands/software-agent-sdk)、[MIT许可](https://github.com/OpenHands/software-agent-sdk/blob/main/LICENSE)、[持久会话](https://docs.openhands.dev/sdk/guides/convo-persistence)|完整类型化事件、执行宿主与本地/隔离远程工作区适配，适合作为替代宿主|需实际运行环境/模型合法可用，不能继承私有Dot权限或成本；固定版本安全审查仍需|
|[Deep Agents](https://docs.langchain.com/oss/javascript/deepagents/overview)、[LangGraph持久化](https://docs.langchain.com/oss/python/langgraph/persistence)|已有规划、子代理、文件系统后端、大输出卸载、技能和上下文处理；检查点与跨线程存储分离|不要在Codex外再叠Deep Agents+OpenHands三套调度。与原始宿主选择其一，明确中断副作用幂等|
|[Temporal durable execution](https://docs.temporal.io/durable-execution)、[Activities](https://docs.temporal.io/activity-definition)|持久事件历史、重放恢复、worker队列、计时与重试分类解决真正多日执行|重放不是外部操作绝对一次，需幂等与权威范围控制；初期GitHub Actions/任务ID若足够，不必引入额外服务|
|[DVC stage/deps](https://doc.dvc.org/user-guide/pipelines/defining-pipelines)、[run-cache](https://doc.dvc.org/user-guide/pipelines/run-cache)、[Bazel hermeticity](https://bazel.build/basics/hermeticity)|按输入依赖、参数、命令、产物版本复用确定性执行，代替大量手写的版本流|DVC可本地缓存，私有真实数据绝不默认同步；Bazel较重，按实际收益选择|
|[SQLite FTS5](https://www.sqlite.org/fts5.html)、[Letta memory blocks](https://docs.letta.com/v1-sdk/memory/memory-blocks)|标准检索、可读写/共享记忆。对机器ID/错误先用普通源码与词法检索|记忆更新可冲突，非自动认知提升。当前模型收益待测；中文分词、语义检索需要独立对照|
|[GitHub Artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts)、[Attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)、[SLSA provenance](https://slsa.dev/spec/v1.2/build-provenance)|标准产物、构建来源和签名证明，替代日常手工Base64/哈希搬运，保留精确二进制|证明出处非语义正确；GitHub特定计划/私库功能及出现过的保留期限需要核验；原件保管独立性仍单独验证|
|[Inspect AI](https://inspect.aisi.org.uk/tutorial.html)、[运行日志](https://inspect.aisi.org.uk/eval-logs.html)、[评分](https://inspect.aisi.org.uk/scoring-policy.html)|真实agent沙箱、冻结task/sample/scorer、错误和分数分开、重评分/恢复，替代大量主观评分|不能在没有服务调用与配对成本条件时假装评估已经执行；权限、预算保持原样|

具体反证 FR038/039：GitHub官方[跨平台换行配置](https://docs.github.com/en/get-started/git-basics/configuring-git-to-handle-line-endings?platform=windows)已经明确存在常见CRLF转换解决路径，二进制封装是现有协议的直接应用。FR039的实际两文件换行变化可以进一步抽出最小的跨平台产物策略（优先Git属性、官方artifact/固定二进制），而非再自研一个通用传输系统。证据证明可避免的工程陷阱，不证明所有旧失败相同。

**真正阻碍吸收的因素，按因果性质划分**：
1. 外部不可直接继承：Dot闭源宿主的授权、后台生命周期、远程电脑环境和模型账号权限（实际HOLD）。不可绕过。若要完整自主宿主，需要合法可部署的新执行环境，并实际验证，不宜假称已经接入。
2. 可修正架构：统一入口先于实际工作任务，将成熟组件压缩成狭窄适配器后又重做上层能力。固定源码绑定和证据必要，但不必手写完整依赖/历史校验逻辑在每次读取中。继续增加包装会放大维护负担。
3. 可纠正治理：全能力一次性组合的战略会鼓励关注名义覆盖、分轮冻结/重复审查；需要以真实目标失败条件驱动。成熟技术优先的正确解释是**直接使用完整现成机制，允许删除既有层**，而非每个机制都要拥有DistillFlow自己的外壳。
4. 经济与约束：许可证、实际授权、数据使用、兼容性、维护、模型预算，不能视为吸收成功或一定障碍。OpenHands SDK MIT已核查；其他具体版本的许可证、支持和费用必须在选型前逐项核验。这次不提出未经验证的付费迁移。

## 4. 我的替代架构候选（非实施授权）

一张持久任务/证据图就够开始：Objective → task → attempt → typed outcome → artifact → decision。项目级唯一事实来源，已完成项自动退出前台。任何尝试有终态、可观测原因、重试策略和权限边界。在此之上做派生视图，不再让模型手工维护多份STATE/NEXT_TASK/回执字段。优先采用 Git/GitHub Issues/Actions、SQLite/JSON、DVC式确定性依赖键；跨进程长任务仅有真实需求时评估Temporal等，不默认堆积容器、数据库和服务。

执行层：一个成熟宿主（现有Dot；可合法用时Codex/Claude Code/OpenHands三选一），让宿主负责会话、工具、权限和生命周期；单一任务队列、可恢复检查点、标准CI。工具直接调用，不强迫每次经DF。若无法在现有宿主接入，就让工具以合法本地/远端标准接口独立使用，不宣称全部自动挂载。

科研层：DF-FR专业领域程序优先。保存有实际价值的**可重用方法、失败原因、适用条件、输入/输出版本、清楚的不确定性、授权与失效范围**。标准知识检索先用源代码/索引/FTS，语义与主动注入只在对照支持时增加。源证据、许可/权限和业务验收分别管理。不要缓存尚未生效的授权或变化中的行情。失败和UNKNOWN属于资产，不只是负分。

治理层：风险分层而非每轮同一仪式。
- 可逆、低风险、确定性工程：直接实现+自动测试/CI+程序生成回执；不要求每个UI或修复重新双席提示词和八维评分。
- 复杂科研假设、验证口径、权限/真实数据、支出、不可逆事项：保留前瞻冻结、独立反证、Owner授权与验收。
- 矛盾结果：独立冷评优先检查首次差异；通常基于固定真实回执重新核验，不重复原生或付费调用；传输/HOLD与允许重试严格区分。
- 交付节点：以真实Owner可用能力、准确性、可靠性、资源成本和失败分母为依据，高风险需要独立审查；不用轮次作为进度目标。

保留：用户资产、原件、真实失败、局部合格工具（源绑定、类型化求解、角色判定、准确投影、独立账本、幂等/不重发）、真实产品和授权边界。
冻结/候选删除：阶段专用兼容桥、硬编码历史路径与版本、完整性重复遍历、自制的泛代理调度和计数层；不再把全部旧实验脚本打包为正式依赖。先做旁路对照再决定，**不破坏归档、不现在删除代码**。
吸收/替换：Git二进制工件、DVC/CI依赖图、原生hooks/skills/agent session、Inspect真实测试和标准日志；有实证需求才引入Temporal。以“替换减少工作”为检验，不以支持框架数量证明竞争力。

## 5. 如何证明我这个批评也是错的

前瞻配对选择真实自然任务：代码修复、真实故障恢复、无历史新会话接手、跨阶段复杂研发。至少若干组重复，先冻结任务和盲评标准、模型版本/推理强度/工具可用性/权限/预算/初始分支/时间环境，随机分配、严格区分未知与失败，不能把结果已知的历史回放当未见实验。
- A：当前原生Dot + Git/GitHub + 已有标准技能和同一领域成熟工具。
- B：A + 最薄的机器可读任务、证据/版本资产和标准CI/DVC式工具。
- C：完整DistillFlow，同样模型与工具能力。若换宿主或模型另做可归因实验，避免偷换被测对象。
- 主要结果：客观正确性/质量与失败相关指标，完整任务完成成本（推理、工具、重复启动、等待、人工审批、调试、维护）、实际用户动作、重复副作用、交接恢复、证据有效性。只在质量约束相当时比较速度和资源。
- 报告成对差异与不确定性（小样本时不宣称总体领先），失败和未完成全纳入；Token/cache/费用不可观测则UNKNOWN，不用字节替代。用Inspect官方机制冻结可运行测试、隔离和日志，风险门槛不因实验组不同而降低。若无法取得同模型同资源真实计量，不强行结论；本轮没有新增费用或运行。
- 若B与C一样好或更好，逐步退役C额外的通用层；若A也一样好，连B都应缩为技能/证据工具。只有稳定证据表明C在真实任务上提高成功率、质量、可靠性或同质总成本，才扩大独立系统。不能事先要求正收益。

相关方法：[SWE-bench 可执行真实代码问题](https://arxiv.org/abs/2310.06770)；[Lost in the Middle](https://arxiv.org/abs/2307.03172)支持特定模型/任务中上下文位置影响的既有观察，不代表当下Dot或现有压缩方案提升。

## 6. 最值得优先研究的唯一差异化候选

不是“能装多少框架”，不是“自动运行多少轮”，也不是“比旧版本省多少字节”。是**经过真实验证的失败与知识如何从一个独立宿主/任务转移到另一宿主/任务，依然可直接使用、可复核、知道何时无效、避免无效试验，并减少真正的完成成本**。它有实际历史动机，但现阶段仍待证。若标准Git+技能已经足够实现这件事，就把DistillFlow降为一个开源资产协议和工具箱，完全接受此结论。

### 决策建议（不直接执行）
1. 先停止扩张通用功能，记录上述候选，不中断已实质开工的FR040与FR041及其安全边界。
2. 以未来自然任务选择薄层基线，先作只读/非破坏性对照、冻结标准，不引入新付费试验。
3. 对每个现有适配器以真实使用/依赖成本决定保留、吸收、替换、停止投入；不要因历史投资或Owner喜爱而保留冗余。
4. 在Owner另行战略批准前，不迁移、不删除、不改冻结PRD、不发布，也不降低G2。目标由“证明我做得好”改为“用最少架构取得可验证的结果”。

**最终结论：DistillFlow可以有价值，但其价值绝不来自必须作为一个独立的庞大系统存在。最成熟的DistillFlow，也许是一层很薄的开源科研资产协议、一组直接可用的工具和证据，以及一个能在必要时诚实退场的设计。**
