# DistillFlow V1 落地与验收大复盘 · 决策草案

固定：产品 `8d0f3a6eb33a83409773f3266664c0872d5a7e2d` / 0.89.0；112 工程归档 `9403e83be1f8aa26ae4ffad78f6b504a4a567974`；工程与上轮研究切面 `c6891d9e5af5fbadcad1609c00ef69362e5da719`；愿景/灵感 `5f6962ee6bb250fe92be064a569e0f102f91f325`。依据原 PRD V1.0 整理版全文与原 013-P1 7,014 行逐段读取，核对 013-P2、STATE 和最有区分力的固定证据。保留 29 项要求、54 项断言、68 项实验、228 条冻结关系；不重贴私有原件。不以部分工程回执穷尽未知事实。独立三路研究与冷复读；不是实施、变更、生效、授权或验收。

## 1. 裁决

**0.89.0 通过有界普通离线的云端工程验证，可以进入验收准备；不通过完整 V1 现行验收，也未获原机操作、候选分发或正式验收批准。** 现在不必重新做一套产品，不能给 112 改名为完整 V1。112 是有实体代码和真实安装行为的候选，不是单纯模型报告；但其正例由自动合成见证驱动，不是用户真人或主用模型接力。Windows+Linux 分别构建的外套件字节一致，不是同一份转运原件；Linux 没跑 Windows 功能。那个唯一的完整离线用例不证明全场景产品可用性。

| 决策路线 | 当前判定 | 代价／价值 |
|---|---|---|
| A. 现行完整 V1 原样验收 | **HOLD** | 保留全部已定覆盖证据。仍需解决真实授权/证据、两模型交接、E03/E04、未覆盖产品面及适用 U；不存在只补两个缺口即自动过的通道。 |
| B. 单独的“普通离线预览” | **可准备，未批准交付或验收** | 是一个真实里程碑，但仅能验据其承诺：核包、离线初用、支持的有界核验、留存、新进程重开及适用拒绝。可以另行授权在干净云端/其他允许环境试用；现阶段不提前用 Owner 原机、不同标签、别声称 V1 或触发 043。 |
| C. 版本化等效改验后的完整 V1（推荐） | **可提交 Owner 决策；尚待证明** | 以模型可完成的结果、独立安全证据和允许的真实范围为中心。替换固定实现与证明位置，不默认删减承诺或冻结统计门。先明确适用声明，再做云端有代表性的真实交接和独立验证；通过后只让原机证明它独有的事实。 |

## 2. 从愿景倒推 V1，但不把远期灵感变成门槛

原 PRD 中，人掌握目标、授权、停止与验收；模型和程序在界内承担研究、执行、验证及状态维持。V1 的关键产品句子是：**从一个由用户掌握的项目出发，模型能沿可追溯的状态做一次有界工作，换一个合格模型后仍可接着做，不靠用户重口述，产出能被第三方复核。** 这不是对原条目的替换；FR-06 原文有串并行与条件工作流，而 MVP 段后移复杂协作。代表性串行可以是主用故事，不能未经断言映射就宣告其他适用情况通过。FR-01 的云、本地和受支持外部接入与真实能力、FR-05 的选择性读取与原件无损、FR-10 的成功任务成本、FR-13 的隔离与撤权仍要分别裁决。

- **灵感库**：按固定标题核对 52 个独立 ID（早期 4 条＋001–048）；旧战略索引覆盖 48，不能据此漏掉后来四条。借其精神，不复制功能清单：005 把工具可发现性变成实测而非目录存在；008 事实资格、025 注意力强调读对而非读多；031 验收可判定；037/043 以做真实工程形成反馈；044 控制重复验证成本而不是少测就算赢；045–048 仍是候选研究，不是体系已验证或 V1 门。
- **V1.5（043）**：在 V1 正式验收之后、L2 之前。优先让 Dot 用 DistillFlow 建设 DistillFlow，再考虑其他获准 Agent 与普通 Chat。A 轨做认知求解增强（AIF/FGAO/PCS/UGCD/CNIA），B 轨提高工作流（ACPN/IDR/SBEA，044 横切），比较原 V1+Dot、A、B、A+B，匹配任务、权限与资源，计正确率、独立产出、返工、协调、维护和全成本，不承诺叠乘增益。V1 只须交付可交接的基础；不要求 Dot 已具备通用原生接入、自主记忆注入或全套工具注入。
- **L2** 以 CAR、AEM、工具注册与六类配套能力整合资源；**L3** 用未见任务证明认知资产能跨模型继承、适配及有限重组，独立判净收益；**L4** 优先有界编程方法创造并独立验，不等于通用 L4；**L5** 在独立验收/停止边界内研究方法自身演进，**L6** 可信集体智能，后二者休眠。保持用户所有、版本/来源、受支持接口、停止与可迁移，使未来有路，不提前建平台。
- [V1.5 接入探针](https://github.com/eleancorleone-png/DistillFlow/blob/5f6962ee6bb250fe92be064a569e0f102f91f325/vision/research/DF-V15-ACCESS-PROBE-001.md) 只证明活动限定的合成 CAR 与 Dot Linux doctor；产品上下文入口 HOLD、透明注入及精确归因未证。[V1.5 认知 E03-R2](https://github.com/eleancorleone-png/DistillFlow/blob/5f6962ee6bb250fe92be064a569e0f102f91f325/vision/research/DF-V15-COGNITIVE-PROBE-002-E03-R2-VERIFICATION.md) 的材料回放与 V1 阶段六 E03 完全不同；合成盲评或 E06-R2 天花板效应不证明生产力提升或当前发运。

## 3. 现有资产与仍未证明的产品面

P1 的 29 项主映射全部列于下表；“已有”按指定资产适用域，不表示其余需求已通过或本版已汇总所有历史分支。

| 工作包 · 主要需求 | 资产类型和可复用事实 | 剩余证据及限制 |
|---|---|---|
| W01 · NFR-01、NFR-05 | 早期本地骨架已在限域验收；112 有真实无源码安装。 | 不推出整个组件可替换性、依赖治理或最终投放包资格。 |
| W02 · NFR-04、NFR-07、DEV-06 | [098](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W02-PROTECTED-SYNTHETIC-PROJECT-REOPEN-098/README.md)、[099](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W02-PROTECTED-CLEAN-SHUTDOWN-REOPEN-099/README.md)：隔离角色下原生合成项目、ACL、CAS、可信进程干净退出后重新授权重开；普通本地路径另有 106/111。 | 不是任意故障或整域回滚证明。当前真实工作区持久性、用户可迁移/备份恢复仍按交付声明实测。 |
| W03 · FR-13、DEV-02 | [043](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-V1-INSTALLED-PINNED-DATA-VERIFICATION-043/README.md)、[074](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W11-INSTALLED-PINNED-INTEGER-PILOT-074/README.md)：限定公开合成例、独立确认、隔离副本真实效果和写后故障拒绝。 | 不代表任意项目执行权；当前真实授权、敏感外发、撤销与停止按实际范围验证。 |
| W04 · FR-10、NFR-02、NFR-03、NFR-09 | [053](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W04-INSTALLED-CANDIDATE-BUDGET-DECISION-053/README.md)、[095](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W04-DEEPSEEK-ATTEMPT-BUDGET-ADMISSION-095/README.md)：历史限域计量、本次预算拒绝；095 未发请求。 | 没有当前安装版合格的实际正例、单次归因及结算；不能把预留或历史估价算现在的账。 |
| W05 · FR-01、FR-07 | [049](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W05-INSTALLED-HANDOFF-ROUTE-RECHECK-049/README.md)：已安装合成通道复核及有限回退；历史有真实 API 切片。 | 当代候选对宣称的云／本地／外部渠道、模型资格、路由与真实效果尚无完整证明。 |
| W06 · FR-02、FR-03、FR-08 | [056](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W06-INSTALLED-SELECTED-TASK-TEXT-056/README.md)、[109](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W06-GUIDED-FIRST-OFFLINE-DRAFT-109/README.md)：指定 UTF-8、保留原字节、结构化或原文 UNSENT、明确授权留存。 | 不是通用语义保真或已注册语言/DSL/目标模型渲染全覆盖；实际计量未由此证明。 |
| W07 · FR-05、DEV-01 | [个人 FILE R30](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W07-FILE-PERSONAL-CONTRACT-REDESIGN-AND-CLOSURE-030/README.md)、[历史 R39](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W07-CROSS-TURN-CONTEXT-REUSE-AND-INCREMENTAL-READ-039/README.md)：原件保管和有界逻辑增量证据；[005](../DF6-V1-CLOUD-PRODUCT-UNBLOCK-005/README.md)集成离线 RT。 | Q01/Q02/Q03-RT/FILE/Q04 分开判。R39 一小组真实历史调用不证明当前资格；逻辑读字节不是物理读，不支持泛化净节省。E03 仍开放。 |
| W08 · FR-04 | [006](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W08-SYNTHETIC-REVOCATION-RESTART-006/README.md)、[066](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W08-INSTALLED-PUBLISHED-CONTEXT-DELIVERY-BINDING-066/README.md)、[083](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W08-W09-SYNTHETIC-BOUND-RECEIVE-083/README.md)：同项目合成守卫，固定版重新派生与拒绝，指定范围只读接收。 | 不等于两个真实项目的公共来源使用、私有拒绝或四条实际持久路径各自证明；E04 开放。 |
| W09 · FR-06、DEV-03 | [067](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W09-INSTALLED-ATTEMPT-OUTCOME-BOUNDARY-067/README.md)、[093](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W09-W11-INSTALLED-DRAFT-BOUND-VERIFICATION-093/README.md)：合成续作未知不重试、草稿和版本绑定、可从已留存草稿继续离线核验。 | 没有此候选两名合格且可区分模型的真实交接，跨模型不得由同一会话、Echo、CAR 或手填摘要顶替；最小编排覆盖须依现行断言裁决。 |
| W10 · FR-09、DEV-05 | [030](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W10-INSTALLED-TASK-BOUND-LOCAL-REUSE-030/README.md)、[071](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W10-W12-INSTALLED-RESEARCH-UNSENT-PREVIEW-071/README.md)：本地有界历史复用和资料/指令分离。 | 不证明安装版真实外部研究、许可、有效期或 PoC 全链；按风险与所宣称层级另证。 |
| W11 · FR-11、DEV-04、NFR-08 | [110](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W11-CURRENT-OFFLINE-DRAFT-DATA-VERIFY-110/README.md)、[111](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W11-KEEP-CURRENT-LOCAL-VERIFY-RESULT-111/README.md)：普通 Windows 源码外独立检查后，整数合成 MATCH/MISMATCH；一次明确留存和移除输入后新进程精确读回。 | 本地一致性不是独立来源、一般执行观察、外部证据保管或真实效果。110 双结果不等于 111 两类均做留存；未知中断维持未知。 |
| W12 · FR-12 | [071](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W10-W12-INSTALLED-RESEARCH-UNSENT-PREVIEW-071/README.md) 等真实托管浏览器片段和 109–112 CLI 组合已经可用。 | 没有完整 12 视图与真实动作矩阵的同版本通过记录；把主用户入口从 GUI 移到工具/CLI 可作为等效提案，不能把缺工具的界面或打印状态算完成。 |
| W13 · FR-14、NFR-06 | [040](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W13-INSTALLED-VERIFIED-OUTCOME-SHADOW-COMPARISON-040/README.md) 只读影子观察；[096](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W13-SHADOW-OBSERVATION-VERSION-ROLLBACK-096/README.md) 没有获准消费者，未进运行。 | 没有通用重复失败识别、真实效果升级、自我进化证据；V1 先对可观察性与相应策略版本/回退作证，条件增强不提前。 |
| W14 · 整合阶段七准备 | [103](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W14-INDEPENDENT-INSTALLED-TREE-VERIFY-103/README.md) 包外校验；[112](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-W14-FIXED-OFFLINE-DELIVERY-KIT-112/README.md) 的固定四文件套件同字节复建，Windows 738/738 与 Linux 577 +161 跳过。 | 不等于包已交付、真人可装、原机已测、全平台同功能或阶段七通过。 |


## 4. 两个著名缺口只是两类门，不能互相替代

**G1 真实委托与同轮证据（097/095）。** 当前未核实合格的受保护发送方和独立原始证据保管；并未证明它们不存在。预算源、每次准入与实际账也分别独立。建议优先看受支持宿主能否核对当次授权、目标账号或租户、准确范围和预算，并提供候选不能改写的同次原始证据；只有缺项才考虑薄代理。产品可提交计划并按尝试号查回，不必持钥。无证据的断线保持 UNKNOWN，保留应保留的额度且不重发、不自动更换供应商；合法拒绝、实际发出、有回包、独立对账、语义结果分别记。预留不是实际结算，服务方 ID 不是授权，历史调用不是当前正例。新真实调用及费用仍须另批。

**G2 受保护项目续作（104）。** 历史 098/099/101 已在云端合成隔离角色证明部分直接读取/元数据与恢复；104 是另一条便于真实使用的可信前台路线，只过源码回归，本机免额外流程的双向身份试验在构建阶段停下。不是“没有原生试过”，也不是“原生方案无解”。改变目标建议按需要证明：指定版本接续可使用获准最小投影，必须验证新接收方、项目、来源版本、此刻的读权限和撤销；只问当前断言可让受限工具靠近原件返回最小结论；只有场景确实要读取动态正文／补丁或写入，才要求真实源访问，并保留对应证明。投影不能冒充实时项目，历史回执不能授权，撤销不能追回已经外传的内容。新的实际受保护访问及操作仍须另批。

**更广的云端必需证明。** 不以两缺口作为唯一清单：

- **独立模型交接**：同一允许的实际任务、两名合格的可区分模型、新会话或进程、确切版本、工具效果及独立读回；同模型新会话是恢复对照，不是模型差异的证据。按适用断言涵盖最低串行/条件/并行行为或独立处置，不能把 Echo、同进程、手写补上下文或模型投票当真实工作。
- **E03（原 DF12-AUD-03）**：同任务配对、独立登记所需依赖域，核对两臂原生观测下的事件、片段、版本、授权代和可达性；重复、必要补读、不可观察分报，不以候选日志或本地逻辑字节顶物理证据。等效重证应具明确量纲和相同可裁决结果，不补造历史，满足 R3 资格与独立批准。
- **E04（原 DF12-AUD-04）**：同轮独立选定公共来源及精确版本，真实接收或适用模型使用、私有拒绝、撤销后引用／缓存／索引／恢复四路和关联独立交接，核错运行和中断。明确可见违规即 FAIL，没观察到或证据缺失是 INSUFFICIENT，不是 PASS。
- **W12 与适用接口**：逐个映射对话、模型、项目、文件、记忆、上下文、工作流、计量、研究、日志、批准/验收、普通/调试模式，说明在拟交付使用模式里如何实际可达、被拒绝或降级。采用工具、CLI 或可移植视图替代特定界面须前瞻裁决等效，不能只摆占位。
- **U01–U08**：分别确定目标宿主/存储与安全配置、接口/模型/对照、币种预算和统一分母、数据与保留/外传/恢复、并发及期限/丢失边界、制品/许可证/安装升级与恢复、实际执行与停止重放处置、独立验收保管/保留集/配对与候选对照锁定。只对所宣称效果绑定适用 U，并明确不适用的理由。真实环境不是默认一定原机，阶段七仍按独立授权。
- **数值目标不偷换。** 原 PRD 的 40% 输入、50% 非必要输出、60% 交接和 30% 成功任务综合成本是未实测的研发验收目标。现有 P1 在 E03 处明确保持 40% 输入、60% 交接门，FR-06/FR-08、成本等亦有引用口径；不得据“研发目标”字样把所有阈值降级。若认为某门不再对应产品价值，必须单独提出前瞻改动、同分母基线、所放弃的声明、风险和独立判据；未获批准前保留。真实原件完整、测试范围内关键约束完整、已观察越权为零、任务成功不低于基线和故障恢复不能用节省指标换取。一个成功任务只证明链路，不证明统计改善。

## 5. 建议修改的是验收定义，不是另开大工程

| 可提交 Owner 的修订项 | 等效最低要求 | 不允许宣称 |
|---|---|---|
| 将固定 Windows 账户/进程布局改为“合格接收方在当前授权下恢复精确项目版本” | 独立观察目标、来源谱系、接收方和当前允许/撤销；错项目、错版本、过期和非授权接收方必须拒绝；涉及动态正文／写入另测。 | 有投影即读到实时原件；能确认用户名即已经双向认证。 |
| 将产品自己持钥、发送与留证改为“实际合格效果可由允许的执行端完成” | 记录准确范围、独立权限、执行前计量边界、同轮正反例、可复核原始证据、UNKNOWN 停止及真实已观察效果。 | 人工导入＝受控自动发送；一个厂商 ID＝独立授权、正确性和账单都通过。 |
| 将单机重复走完整旧回归改为“云端独立证据＋实机差异” | 同一固定制品/同一声明的现有证据复用；目标差异另测，故障和允许操作未获同等证据保留 HOLD。 | 型号不同、权限不同、版本换了也能复用；旧 FAIL 或 UNKNOWN 因为场景改名就变 PASS。 |
| 将 V1 用户主用路径定义为“模型接手，Owner 负责关键决定” | 用户不重讲旧上下文；同一可定位任务、版本、证据可被下一位模型从实际接口取得并作一个允许动作。用原任务的对照与同质比较；不在当前轮引入 V1.5 全套自动化。 | “能显示返回值”＝模型真会用；一个实例＝总体增益。 |

上轮记录的更大胆选项仍保留：有获准工具按需拉取、没有则用主动导出的最小接续包，数据旁受限核验按真实需求使用；不设永远通用的上下文包、不存全聊天、不建万能网关。目标是证明最少什么信息能使模型做对下一步，其余不装进产品基线。对任务和向模型披露的内容做最小化，绝不弱化当前权限去降低摩擦。

## 6. 新实机验收脚本：原机只证云端不能代表的部分

**前置**：确定评审采用 A、B 或 C；定义固定产品及完整外套件摘要与独立可信出处，渠道及版本明确；先在获准云端验证需保护的实际能力、当前版本和相应反例，冻结参考、适用范围和独立见证分工。原机仅在完整候选形成后、Owner 明确批准时使用。若 Owner 有意允许窄预览提前上原机，必须单独批准这个例外；默认先在另获准的干净非原机上做预览。不得因研究授权分发/安装、发模型、读保护数据或花钱。

1. **新装**：全新普通 Windows 用户环境，无旧项目、运行配置、开发检出、提升权限。只取核过的包和公开说明列明的依赖，外置 103 校验先于任何产品代码；记操作系统、普通身份、实际包/指南摘要、初次安装的异常和手工步骤。不默默用开发工具补安装。
2. **第一个任务**：Owner 选一个未随套件附带的、公开或合成但有实际工作效果的编程任务。A 按交付说明使用实际入口，完成可独立判定的候选结果或验证，持久留存前明确确认、不覆盖，保留原件和结果的版本/证据。实际写入执行如在候选承诺内，只用合法隔离副本且另验真实变化；如果只支持离线整数核验，如实标该作用域，别靠样例成功扩成一般编码能力。
3. **中断后接手**：正常关闭后新进程或重启；在约定支持的模式中，B（完整 V1 的主用路径用可区分模型；同模型／原机离线本地重开只能证明自己的范围）只获允许的入口与资料，能找对版本、约束、未决与证据，完成一个真实合法下一步，例如对现存验证提出一条可核验续作或作必要澄清；不重跑已知结果，不手工转述或借旧授权。若实际宿主只能依法显式转交可信接续物，允许用户确认接收，不让人手工补事后遗漏内容；记录操作次数。
4. **真实差异反例和恢复**：检查原机真实路径/普通权限、重新登录或重启后的持久性、选错项目或版本、取消/停止、无覆盖和既有数据不变；结果对真实核验依赖是否适配。按所声称的范围验证撤销、导出/备份恢复或升级；只读情形不额外写生产数据。受保护外发和独立计量在适格环境另证，不向原机塞密钥或把所有 68 个实验重跑一遍。
5. **独立签收**：记候选固定值、场景、命令或实际产品入口、各模型真实身份的可证明范围、版本、实际效果、失败和证据归属，保留最少必须的原件，用户能停止。只有该项实际通过才签该项；错误或观察到越权是 FAIL，缺必要观测、宿主或权限是 INSUFFICIENT/HOLD，限域通过不晋升正式阶段。阶段七依 Owner 独立授予，不反推。

## 7. 决策顺序和停止线

1. 先批准或拒绝**同等证明力、只改实现与验场**的逐条前瞻差异；明确保留旧契约，历史结果永不改写。不强制要么发布、要么继续开发 N 轮。
2. 桌面判别：取首次跨模型接手与“可能已发、未收到执行编号”的反例，从 112 固定包和现有资产画证据来源。只有能指出当前候选没有合法下一动作，才批准最短必要开发；若无合格真实执行端，不发动新的泛盘点、不以额外预算故意让同一门变绿。
3. 固定至少一个已授权的、对系统来说未见的任务，在受支持的宿主走模型—状态—独立结果；先决定缺失的正确能力与证据，再决定能否由等效工具、宿主或保管者提供。跑通不等于全量放行。若只想先用现成结果，另选离线预览；不要把预览造成新的长期维护分支。
4. 核准云端证据，候选、对照和声明锁定后再到原机；独立裁决是否完整落地。只有真正通过已批准的 V1 结论，才开启 043。质量和使用是否受益以后在 V1.5 比较，当前不背指标先交作业。

本研究没有修改 PRD、013-P1/P2、既有验收、工程指针或 V1.5/L2 状态。既未安装、运行新试验、发模型、触及原机或分发制品，也不自动开启下一工程轮。


## 8. Owner 补充：云端缓存收益优先于单看 Token 降幅

本轮将验收建议的**价值判断**改为：在同等正确性、原文保真、权限和安全约束下，优先降低完成一个合格任务的实际全成本和耗时。**缓存命中率是解释收益的指标，不是发布 KPI，也不替代旧正式阈值。** 看总输入之外，再看实际命中/未命中、输出/推理与缓存写入（宿主若可见）、重试及验证的费用和人工时间。按服务端字段计量，未知单列；结算拿不到时只能报明示费率估算或未知，不能用订阅额度猜精确 Token。缓存命中也不等于本地物理读减少、进度成功或文件仍可不用读取。

假设：在**同一授权域、同一当前来源版本的任务**里，稳定公共结构或已获准的稳定前缀＋追加当前任务变化，有时比每轮重新改写为更短的提示词更经济。若更短提示词改动开头，可能丢掉原有命中；反过来，首次冷启动、版本/授权变更、多次间隔或供应商不支持时，较短的精准输入可能更好。不得为缓存继续发送过期限制、被撤内容或他项目私有数据；许可或版本变化时优先停止或重新取证，不为命中保留越权字节。不把本地检索缓存、服务商输入缓存与跨模型交接当成一种资产。

未来获准后同任务、同模型版本/渠道、相同质量与安全测量对照三臂：现行任务自然接续；每轮只追求压缩；稳定已授权前缀＋最小增量（必要时按权限变化重建）。分首次冷启动、连续命中、停顿后/换版本失效分层；预热写入/构建、失败和退回也计入，不只挑热的成功轮。报告逐臂服务端输入、命中与未命中、缓存写入可见性、输出、已结算与估算分开、首响应和整任务时间、合格率、返工与用户介入。命中率可按可观察的输入 Token 加权，多渠道/模型分别报；样本太小就不做强结论。拒绝用扩大无关前缀“造”出高命中率。哪条路线实际更省才采用；若质量退步、需要额外披露或收益不能复核，保持原行为。[DeepSeek 缓存文档](https://api-docs.deepseek.com/guides/kv_cache/) · [OpenAI 提示词缓存文档](https://developers.openai.com/api/docs/guides/prompt-caching)。

若要将此改为**正式验收条件**，拟在前瞻变更中列明：现有输入 Token、非必要输出、交接和综合成本分别保留为原口径证据；新设的“缓存感知总成本/时延”优先排序只在质量安全硬门之后。要替换既有任一硬阈值则必须明确适用断言、同等证明力或所缩减产品声明、按历史对照如何报告及 Owner 单独批准。此次方向修正不签发数值门的修改，不触发实际使用或计量。

## 独立冷复读采纳的修订

- 把离线预览、完整候选、实际分发、原机操作、阶段七拆开；“不在原机测”不代表任何原承诺不需测试。
- B 必须完成**此前未执行、可独立判定的合法下一步**。若只复述 A 的答案，不单独算续作证据；跨模型角色按宿主可观察的隔离与资格记录。
- 托管回执要与产品实际做过的选择、信息交付、授权边界和结果回收分别对照。外部回执只能证明它能观察的事实，不会凭空替代这几段产品义务。精确版本快照只证明对应版本读取。
- 正式量化前固定原分母、配对、缓存处境、测量点及失败判据；228 对应关系不是新的原机任务数。缓存研究与两个独立正式证据门并行定位，不能相互冒充。


## 固定阅读与来源边界

- [原始灵感库](https://github.com/eleancorleone-png/DistillFlow/blob/5f6962ee6bb250fe92be064a569e0f102f91f325/vision/inspiration-vault/DF-INSPIRATION-VAULT.md) · [战略总览](https://github.com/eleancorleone-png/DistillFlow/blob/5f6962ee6bb250fe92be064a569e0f102f91f325/vision/STRATEGY-ATLAS-R5.md) · [R5 有界主线](https://github.com/eleancorleone-png/DistillFlow/blob/5f6962ee6bb250fe92be064a569e0f102f91f325/vision/active/DF-VISION-R5.md) · [L2](https://github.com/eleancorleone-png/DistillFlow/blob/5f6962ee6bb250fe92be064a569e0f102f91f325/vision/active/DF-VISION-R5-L2-FOUNDATION.md) · [L5/L6 远景](https://github.com/eleancorleone-png/DistillFlow/blob/5f6962ee6bb250fe92be064a569e0f102f91f325/vision/future/DF-FUTURE-VISION.md)。043/044 读原条目；不是当前工程指令。
- [013-P2](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-V1-CLOUD-PRODUCT-UNBLOCK-005/013-P2.md) · [工程状态](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/STATE.json) · [097 只读准入](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF6-V1-PROTECTED-FIRST-MODEL-ADMISSION-097/continuation-receipt.json) · [上轮模型原生架构研究](https://github.com/eleancorleone-png/DistillFlow/blob/c6891d9e5af5fbadcad1609c00ef69362e5da719/.handoff/checkpoints/DF-V1-MODEL-FIRST-BOUNDARIES-RESEARCH-001/README.md)。
- PRD V1.0 原归档与 013-P1 原计划均从授权原件读取。本报告只输出公开工程可复核的编号、边界和研究结论，不附受限原文、控制人资料、密钥、用户工作区或原始隐私证据。对 013-P1 的实验状态判断仅指冻结计划里的基线值，历史/随后局部实测仍在其对应回执下。
