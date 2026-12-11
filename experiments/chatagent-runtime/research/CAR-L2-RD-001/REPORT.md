# CAR-L2-RD-001 — 半人工协同逐项技术研判 R2

## 判定与证据口径

规范基线：CAR-INIT-001-R2（ZIP SHA-256 `da2aa0f364d65d3b59b751cf7d17450bb5b2229652c7719f55fe2bd51782f6c0`；原始验收文件 SHA-256 `84515636a7db5dd6a1b413bea88c5f471d8749f81693f2336e1384015ce8d4b7`），叠加 `CAR-REQ-ADD-001-R1` 和 `CAR-REQ-CHANGE-002-R1`，GitHub 输入固定在 `268b9d532c8a70dce601914e01899ac4eb11a38f`。41 需求、41 断言、82 需求试验种子、10 分级探针、16 原工作包，原历史不改。每条验证列是建议先做的反例/判据，不替代原断言、全部正负例或 P5 冻结。

本轮调研分四组：01–08/39、09–17、18–26/41、27–38/40。仅研判与设计，未运行产品、平台或原生验收。历史 Android/Web 是同会话合成工具回环；用户上报客户端与交互情况、历史独立读回记录证明每项观察到一条回执，不证明跨 Chat 派发、真实软件开发、实测防重放、客户端运行同一版本或 Windows 桌面。Windows 产品宿主资格与 Windows Chat 客户端是两个不同门。离线 local-v2（43 项作者测试，独立静态通过、未独立重跑）是待移植种子，不能充当原生持久恢复、权限、费用、传输或配额证据。

## 开发裁决（建议，不是资格签发）

1. **先打 A 轨 L2**：人点一次启动或按操作单创建/切换会话，程序接管有界领取、固定工具、最小回执和只读对账。手动接力保留明确状态，首次配置操作单独计量。不增加后台唤醒、不暗调用普通 Chat 未开放接口。A-auto 保留未验证，B/SIWC 默认禁用直到当前资格、费用、授权和可验证回执通过独立门。
2. **先自研薄权威核心，再接可替换库**：SQLite 本地状态、CAS/租约/唯一约束、幂等及未知对账、明确审批和项目隔离由 CAR 所有。优先标准库/平台公开 API；MCP SDK、Schema validator、FTS5 等是组件候选，不代理产品权限。完整工作流框架、向量库或付费遥测不是首切依赖。
3. **分轨并行但先锁接口**：权威状态/动作信封一组，CSM 与操作单一组，证据单独判定与指标一组，官方传输/Windows 预检一组。合流前交付故障注入契约：先提交、后丢响应、再重启；不确定就 HOLD，效果只能一次，不能领取新尝试或恢复旧授权。
4. **待门控的顺序**：先提交 `CAR-CHANGE-002-L2-CAPABILITY-AND-ACCEPTANCE-PREFLIGHT-001` 的精确 L2 操作单、测试 oracle、Owner 指标计量口径及 A/B 证据表。随后在已获权范围内做纯离线切片；实机、生产权限、正式放行分别核对。PRD 冻结继续 HOLD，R2 不变；不改 DistillFlow V1，不重启原 Bridge，不启用 L3–L5 或其他轨道，不以安全负例代替实际正例。

## R2 研究稿冷复审修订：不改历史 R2 验收基线

历史产品 R2 逐轨发布候选仍为 `dual_track`、`ordinary_chat_agent`、`manual_only + subscription_agent`、`manual_only`、`subscription_agent` 或 `HOLD`。普通 Chat Agent 要 A-manual 与 A-auto 均合格；仅 A-manual 且 B 未合格时至多条件 `manual_only`。G0 共同硬门（含适用原生 Windows、冻结 oracle、所有必要断言）、G1 安全、G2 条件标签、G3 未选轨确实隔离且剩余风险有独立证据、G4 独立复审资格与 Owner 对精确版本签核，依序不变；非双轨发布还需单独的 Owner 范围变更。HOLD/负例通过均不是正例能力；CAR-L2 不得映射成任何正式 R2 发布结论。档内 R2 是研究稿修订号，与历史不可变 `CAR-INIT-001-R2` 无关。

## 复用准入与开发切片

- **直接复用候选**：CAR 自有 local-v2 的原型与反例（内部），CPython 标准库（PSF），SQLite（公共领域）；安装前锁定版本和功能。FTS5 只有已核版本、中文短词/查询夹具和权限过滤都合格才可用。SQLite 当前原型并未显式验证 journal 模式；先评估单写者 rollback journal、可靠性配置和原生读回，WAL 仅在确有收益且目标构建核实含修复并通过故障测试时评估，未冻结 ADR。数据库事务不等于外部动作 exactly-once。
- **只复用接口/机制**：官方 MCP SDK（MIT）只负责受支持传输；AppContainer/Job Object 等只负责各自宿主能力。现有 Windows 授权、原件、安装、故障恢复和退出清理均未执行。商业分发要复核 CAR 自有公开仓库许可证、第三方版本、模型权重许可证及依赖树；本轮不引入新依赖。
- **只作对照**：LibreChat（MIT）的数据结构可参考，不接管 ChatGPT 原生会话；LangGraph 持久化、Temporal 工作流、OPA 策略均不作为 L2 权威，通用重试不能承诺未知副作用安全；SIWC DevKit 非商业许可且资格、地区和 credits 回退待证，不合并到通用核。未找到满足 CAR 全要求的可直接采用方案，仅限本次检索，不是市场不存在。
- **优先可测试顺序**：A 同版固定工具 → 不静默扩权的真实权限/独立回执 → 受控中断及恢复 → 仅在 Windows 原生验收环境确认安装、退出和隔离 → 再扩首版范围。精确检索/关键词先起步，但语义检索仍是 R31 的能力要求，未验证就保留未通过；单会话合成不是完整 L2，也不是发布。

## 逐条研判矩阵

| 需求 | 断言 / 原工作包 | 复用或自研 | 最小方案 | 先验反例或判据（未跑） | 来源 |
|---|---|---|---|---|---|
| CAR-R-01 双轨模型接入 | CAR-A-01 / W01、W05、W15 | 复用形态＋自研分轨 | 旧私有插件仅作 A 同会话参考；单独记录 A-manual/A-auto/B-programmatic。 | 以独立入口与回执判通道；脚本、拒绝和 B 均不得代 A。 | P1、P2、C1 |
| CAR-R-02 官方授权与撤销 | CAR-A-02 / W03、W05、W15 | 自研授权；复用官方授权机制 | 记录当前账户/工作区/客户端/宿主、范围、期限与撤销；OAuth 不等于 CAR 放行。 | 错轨、过期、撤销竞争和凭据入日志均拒绝；B 活资格未核。 | P2、P3 |
| CAR-R-03 成本及额度 | CAR-A-03 / W03、W05、W13、W15 | 自研六账和硬门 | 分别记普通 Chat、SIWC included Work/Codex allowance、已有 credits、新增 credits、普通 API、其他增量。区分 app credit-use OFF、应用限额低于 100% 的官方条件和 auto-purchase OFF；当前账号/应用未核。 | 缺原生费用或硬预算保证不派发；B preview 不支持 max_output_tokens，未证等效硬门时不降级放行。 | P3、P4 |
| CAR-R-04 模型选择 | CAR-A-04 / W01、W05、W15 | 自研能力表；复用官方目录候选 | 区分建议、请求、实际模型/强度/渠道/计量和来源；目录不能证明实际执行或额度。 | 以目标终态原件核验；静默替换和未知实际身份不能获得该能力声明。 | P1、P4 |
| CAR-R-05 任务计划 | CAR-A-05 / W07、W15 | 复用 graphlib＋自研语义 | 模型只提议有界 DAG；先做节点声明和权限/预算校验，再拓扑排序。 | 缺失前置不会被 graphlib 自动加点掩盖；覆盖环、超限和未授权子任务。 | P5 |
| CAR-R-06 确定性状态机 | CAR-A-06 / W02、W06、W15 | 复用 local-v2 离线种子＋自研 | SQLite 原子状态迁移；任务、模型、工具、复审分别建状态/版本，让 unknown 停点持久化。 | 提交后丢回执再重启且不能读回：效果 1、重试 0、不晋升；旧版、伪造和迟到只隔离。 | C1、C2 |
| CAR-R-07 调度与并发 | CAR-A-07 / W07、W15 | 复用 SQLite 单认领＋自研 | 先限并发 1。SQLite 单认领可借；原型 time.time_ns 是墙钟，不是防回拨或跨启动栅栏。CAR 新建依赖、冲突域、运行代际与效果时 CAS。 | 时钟回拨、重启/还原和过期 worker 不得获得新发送权；没有独立当前代际就 HOLD；队列并发不等于真实模型并发。 | C1、C2 |
| CAR-R-08 结构化动作协议 | CAR-A-08 / W01、W03 | 复用 MCP/Schema 部件＋自研 | 原始 JSON 解码前限制大小并拒重复键、再严 schema；宿主注入并核验动作身份和目的地。 | 错路由/身份/版本拒绝；独立接收与回执来源不能用裸哈希或 mock 证明。 | P6、C1 |
| CAR-R-09 工具注册和真实反馈 | CAR-A-09 / W04、W06、W12、W15 | 复用 MCP 协议＋自研固定动作 | 保留固定 allowlist、原请求/来源绑定；失败、未执行和成功分开。Site 足够则无需新 SDK。 | 以同一真实 A Chat 成功/失败及下一动作和独立回执核验；不执行任意文件或终端。 | P6、C1 |
| CAR-R-10 幂等与交付 | CAR-A-10 / W02、W06、W07、W15 | 复用 SQLite＋自研发送权 | 旧 done 分支只读返回经 caller/lease/结果证明及完整性核对的历史结果，可能晚于 TTL，不是新增效果；CAR 新建当前授权、精确目的地、独立只读证据、效果时栅栏与防克隆。 | 提交后丢响应再重启、独立读回失败：effect_count=1、retry_count=0、HOLD_UNKNOWN、不晋升（历史合成 oracle 的同形重测，不是已通过原生）；批量效果另对照。 | C1、C2 |
| CAR-R-11 恢复与取消 | CAR-A-11 / W06、W11、W13、W15 | 自研持久恢复/停派 | 持久 checkpoint 与撤权；不用框架跨外部效果自动重试。MockPlugin challenge/phase 和 OneChat 预算是进程内。 | 原生分别证停新派发/进程退出/远程尽力撤销/迟到隔离；重启不恢复旧权限或未知尝试。 | C1、M1、K1 |
| CAR-R-12 子 Agent 管理 | CAR-A-12 / W08、W15 | 自研 CSM/任务关系；SDK 作对照 | 区分逻辑角色、排队、真实启动和独立上下文；A 手工、A-auto 与 B 单独形成证据。 | 排队未启动或同上下文换角色不能计独立工作。 | P4、C4、K1 |
| CAR-R-13 隔离与最小权限 | CAR-A-13 / W04、W11、W15 | 复用 Windows 原语＋自研接合 | Windows 候选：预执行核实 AppContainer token/capabilities、默认拒绝 DACL、允许目标、无 breakaway 的 Job；从同一持有句柄绑定 VolumeSerial+FileId 到使用，不按路径重开；身份不是内容版本。 | 实机证明错范围、未批网络/凭据、路径竞态和进程树终止、清理；资格不足只开放受信固定夹具或明确授权的限定只读。 | M1 |
| CAR-R-14 审批与副作用 | CAR-A-14 / W03、W04、W11、W15 | 自研效果时授权 | MCP/OAuth 不是 CAR 执行权；绑定资源、动作、版本、有效期和权限代际；外部效果不存在默认全球原子性。 | 撤销竞争、版本换绑、旧 restore 或超预算不得产生获授权范围外新效果；迟到证据不晋升。 | P2、K1 |
| CAR-R-15 提示注入防护 | CAR-A-15 / W03、W04、W11、W15 | 自研数据/权限分层，复用工具指南 | 资料和工具输出是不可信数据；服务端动作 allowlist/结构校验，不靠过滤器或 prompt 赋权。 | 伪造操作授权、引导改目的地/增加动作不改变权限或产生额外效果。 | C1、K2 |
| CAR-R-16 证据与来源 | CAR-A-16 / W01、W02、W10、W15 | 参考 provenance＋自研原件核验 | 固定原字节和独立来源/目的地；当前 mode=ro 同路径重开不足以证明身份，裸哈希不证明来源。 | 漏页、派生、自报哈希和同名替换不当原件；先保存原字节，不宣称原型规范化符合 RFC 8785。 | C1、K3 |
| CAR-R-17 独立复审 | CAR-A-17 / W09、W15 | 自研冻结审查与证据资格 | 独立取得原件、重作反例/回归并提交受限结论；GitHub 审批辅助，不认证模型上下文本身。 | 同上下文、自审、材料缺失、候选变化均阻断正式资格；本轮报告复审不等于产品 G4。 | E3、K4 |
| CAR-R-18 有限整改 | CAR-A-18 / W09、W15 | 复用历史反例＋自研整改预算 | 按冻结基线和问题谱系计数；本项目预批轮次独立于产品策略；旧 W02 不复用。 | 重启/拆分/更换 Chat 不能洗轮次；无进展、扩大范围或越权 HOLD。 | C2、E1 |
| CAR-R-19 上下文管理 | CAR-A-19 / W08、W10、W15 | 复用工具指南＋自研来源包 | 必需附件、约束、状态及回执按分区版本固定；可参考 BagIt/Schema，不当验收证明。 | 遗漏、截断、项目混入或无来源压缩拒绝；未知效果仅对账。 | C1、E2、P6 |
| CAR-R-20 项目记忆 | CAR-A-20 / W10、W15 | 复用 SQLite＋自研版本与删权 | 项目权限先于查询/排序；显式公共记忆，记录来源、版本、墓碑和独立恢复边界。 | 两项目同名和恢复旧快照不得泄漏、覆盖、恢复撤权或删除记录；secure_delete 不等于备份擦除。 | C2、S2 |
| CAR-R-21 工程交付流程 | CAR-A-21 / W09、W12、W15 | 复用 R2 静态见证＋自研门控 | 保留 G0→G4、逐轨真实软件正例及合成成功/失败整改。按 R2 表给条件候选；仅 A-manual 合格时最多 manual_only，不能授 ordinary_chat_agent；CI 严禁代 Owner。 | 共同硬门未过、任一已知安全失败或 F 性质不明、选中轨安全未证、未选轨隔离/剩余安全不足、缺独立复审/Owner 改范围与精确版签核均拒绝。 | E3 |
| CAR-R-22 可观测与资源限制 | CAR-A-22 / W05、W06、W07、W13、W15 | 复用字节预算/Job Objects＋自研计量 | 时限、步数、任务、输出、进程及费用分账；Job 只约束本地进程，不是隔离或远端撤销。 | N/N+1、截止清理和费用凭证过期；真实额度未知不能填 0，不可证费用安全即停。 | C1、M1、P3 |
| CAR-R-23 本地控制台 | CAR-A-23 / W13、W15 | 复用 argparse/离线中转思路＋自研 | CLI 先展示 pending/blocked/unknown，批准/取消/中转绑定真实任务版本及操作者。 | 错目标、迟到、未知效果不得让控制台重派；远端取消需证据，不是发过命令就取消。 | E1、E4 |
| CAR-R-24 DistillFlow 集成边界 | CAR-A-24 / W14、W15 | 自研六个窄接口；不接 V1 | ModelProvider、ContextProvider、MemoryProvider、ToolProvider、EvidenceProvider、UsageProvider；版本协商、mock/no-op，真实适配及 distillflow_integrated 声明仅在单独获批 P9，非 G2 候选。 | 未安装 DF 仍能启动；六端口不能绕过权限或伪造证据、用量。 | E5 |
| CAR-R-25 部署和归档 | CAR-A-25 / W11、W12、W15 | 复用 Windows 用户安装与 SQLite 备份＋自研 | 版本/日志与当前授权分存；公开档脱敏。当前身份/权限不能靠历史台账恢复。 | 原生标准用户安装、升级失败回滚、退出清理、复原无重复；旧快照不得复活撤销权。 | M2、C2 |
| CAR-R-26 体验与质量基准 | CAR-A-26 / W16 | 复用随机区组与单调钟＋自研口径 | P5 冻结同等难度配对任务/预定顺序/独立质量 oracle；真实计量按轨。 | 保留失败、HOLD 和未终结；无实际证据不声称省钱或更快。 | E6 |
| CAR-R-27 命名规范 | CAR-A-27 / W01、W02、W15 | 自研；复用 UUID 标准 | 分段可逆命名加完整 UUID；别名和平台显示名不作身份。 | 并发、截断、Unicode 和跨项目冲突均不覆盖。 | S1、C4 |
| CAR-R-28 会话身份 | CAR-A-28 / W01、W02、W05、W15 | 自研；复用 UUID 与数据库约束 | 内部 UUID 独立于已验证的轨道/发行方/账户或工作区/原生 ID；B 不借普通 Chat 身份。 | 同名、重命名和跨账号不得合并或派发；未验证外链不能变权威绑定。 | S1、C2 |
| CAR-R-29 命名控制与纠错 | CAR-A-29 / W03、W05、W13、W15 | L2 自研漂移检测／人工改名 | 维护期望与观察标题、版本、时间、证据；不假设开放程序改名/读回。 | 超时、陈旧、错会话停在 pending；有正式精确接口与批准前不自动改名。 | P1、S3 |
| CAR-R-30 会话注册表 | CAR-A-30 / W02、W08、W10、W15 | 复用 SQLite＋自研注册表 | 版本化项目/会话/任务关联、来源及别名；同键同内容幂等。 | 同键异内容、跨项目和未验证链接不能覆盖。 | C2、C4 |
| CAR-R-31 索引检索 | CAR-A-31 / W10、W13、W16、W15 | 复用 FTS5＋自研权限过滤 | 先精确键，关键词用独立授权语料或明确不依赖未授权语料的打分；共享 FTS5 表全局 BM25 不能靠返回行 ACL 解决。三字以下走真实短词回退；语义仍需本地候选和冻结样本/ground truth/top-k。 | 改变隐藏语料时可见排名、数量、摘要必须不变；中文短词和歧义单测；不得用关键词替代语义验收。 | S2、C4 |
| CAR-R-32 生命周期 | CAR-A-32 / W02、W06、W07、W13、W15 | 自研确定性生命周期 | 本地 CAS 及追加事件；远端观察与本地授权分离，归档不是删除。 | 旧版本、状态回退、未知时恢复均不得晋升。 | C1、C2 |
| CAR-R-33 上下文与后继会话 | CAR-A-33 / W05、W06、W08、W10、W15 | 复用 local-v2 预算＋自研交接 | 字节/工具调用硬预算、保留终止帧；交接包固定任务、约束、关键原件、回执、未解决项和下一步；不声称测到宿主实际窗口。 | ACK 不明先读回；旧交接不复活权限；缺件不迁移，L2 后继会话人工开。 | C1、C4 |
| CAR-R-34 会话谱系 | CAR-A-34 / W07、W08、W09、W15 | 自研带类型的会话谱系 | 任务/版本/角色关联分开；保存整改、审核、后继的证据来源。 | 错版、环、跨项目拒绝；单凭角色或标题不证明独立。 | C4 |
| CAR-R-35 统一管理入口 | CAR-A-35 / W10、W13、W16、W15 | 自研只读管理入口 | 先 CLI/结构化查询，后续可加 HTML 投影；写入和派发需各自权限。 | 陈旧/坏链接不能跳到近似目标；显示内容不成为指令。 | C4 |
| CAR-R-36 历史接入与索引重建 | CAR-A-36 / W02、W05、W10、W13、W15 | 复用官方导出作可选历史输入＋自研 | 只接经批准的精确来源；导出是快照，注册表才是权威；索引可重建。 | 来源失败只标不可用；不得顺带删除、合并或解锁，迁移保留 ACL 和墓碑。 | S3、S2、C4 |
| CAR-R-37 一致性与恢复 | CAR-A-37 / W02、W03、W10、W11、W15 | 复用 SQLite＋自研恢复 | CAS/幂等/审计，独立保存权威代际或重登记时重新审批；投影游标可重建。 | ACK 丢失并伴索引故障仍只有一次效果；无法读回 HOLD_UNKNOWN；旧快照不能恢复授权。 | C1、C2、C4 |
| CAR-R-38 项目隔离与权限 | CAR-A-38 / W03、W05、W09、W11、W15 | 自研默认拒绝＋复用宿主隔离机制 | 按动作、项目、账号和轨道判定；搜索、打开、导出、写、派发分别核。 | 撤销、跨项目候选和不允许上传的私密链接均拒绝；Windows 原生隔离另验。 | C4、M1 |
| CAR-R-39 半人工交付与分轨能力声明 | CAR-A-39 / W03、W05、W06、W08、W15 | 复用旧观测办法＋自研 L2 证据 | CAR-LA-02：日常预授权 A 在同一精确 Chat 一次启动后不需中途人工中转；B 以独立明确启动的客户端单验，现禁用。创建/切换/授权按设置或例外另记，不冒充日常 L2 或 A-auto。 | 先核 CSM 登记与已验证绑定、实际固定工具及独立读回；实际越权效果与重复效果必须为 0，已拦下的尝试单列。P5 冻结/P7 另批，未计划确认、结果未知、错轨均不能算一键。 | P1、P2、C3 |
| CAR-R-40 Owner 最小人工操作单 | CAR-A-40 / W01、W07、W08、W09、W10、W13、W15 | 自研确定性 Owner 操作单 | 含任务/版本、轨道、目标或新建理由、标准名、建议模型及推理强度（不冒充实际）、固定输入、完整提示、预期回执和可信返回位置。 | 缺必填、错目标/版本、缺原件或待授权时只发阻塞单；不让操作员找文件或拼提示。 | C4、C5 |
| CAR-R-41 能力等级验收与人工成本计量 | CAR-A-41 / W10、W11、W13、W15、W16 | 复用旧脚本输入检查＋自研授级证据 | 固定全量尝试及初始化名册、逐动作来源、十指标分母；级别和 G0–G4 不互替。 | 漏失败、跨轨、把初始化藏掉、未知填零、用安全 HOLD 计成功均拒绝；旧脚本不是独立核验人。 | C3、C5、E6 |

## 来源

- P1 OpenAI 普通 Chat 插件与官方 extensions：[原件 1](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)、[原件 2](https://developers.openai.com/plugins/build/extensions)、[原件 3](https://developers.openai.com/plugins/build/mcp-events)
- P2 OpenAI 应用权限／身份：[原件 1](https://help.openai.com/en/articles/20001495-managing-app-permissions-in-chatgpt)、[原件 2](https://developers.openai.com/plugins/build/auth)
- P3 OpenAI SIWC 许可使用、额度和费用：[原件 1](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites)、[原件 2](https://developers.openai.com/siwc/token-sharing-open-source/sign-in)、[原件 3](https://github.com/openai/sign-in-with-chatgpt-devkit/blob/main/LICENSE)
- P4 OpenAI SIWC 模型、区域、预览限制：[原件 1](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference)、[原件 2](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations)、[原件 3](https://help.openai.com/en/articles/7947663-chatgpt-and-openai-api-supported-countries-and-territories)
- P5 CPython graphlib / PSF：[原件 1](https://docs.python.org/3/library/graphlib.html)、[原件 2](https://docs.python.org/3/license.html)
- P6 MCP Python SDK / JSON Schema：[原件 1](https://github.com/modelcontextprotocol/python-sdk)、[原件 2](https://json-schema.org/draft/2020-12)、[原件 3](https://docs.python.org/3/library/json.html)
- C1 CAR local-v2 及冷审：[原件 1](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/prototype/local-v2/INTEGRATION.md)、[原件 2](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/prototype/local-v2/COLD-TOOL-GUIDE-REVIEW.md)、[原件 3](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/prototype/local-v2/car_local.py)、[原件 4](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/research/CAR-P2-LOCAL-FAULT-ORACLE-001.md)
- C2 SQLite 官方事务、备份、许可与 WAL：[原件 1](https://sqlite.org/lang_transaction.html)、[原件 2](https://sqlite.org/backup.html)、[原件 3](https://sqlite.org/copyright.html)、[原件 4](https://sqlite.org/wal.html)
- C3 CAR 两端历史预检和证据脚本：[原件 1](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/research/CAR-P2-TWO-SURFACE-PROCEED-20261211.md)、[原件 2](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/research/one-start-evidence-gate.cjs)
- C4 CAR CSM 规范：[原件 1](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/requirements/CAR-REQ-ADD-001-R1/TRACE.json)、[原件 2](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/requirements/CAR-REQ-ADD-001-R1/ARCHITECTURE.md)
- C5 CAR L2 优先级、指标和分级规范：[原件 1](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/requirements/CAR-REQ-CHANGE-002-R1/TRACE-AND-LEVELS.json)、[原件 2](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/requirements/CAR-REQ-CHANGE-002-R1/PRODUCT-ARCHITECTURE.md)
- S1 RFC 9562 UUID：[原件 1](https://www.rfc-editor.org/rfc/rfc9562)
- S2 SQLite FTS5、secure_delete；后续语义候选：[原件 1](https://sqlite.org/fts5.html)、[原件 2](https://sqlite.org/pragma.html#pragma_secure_delete)、[原件 3](https://huggingface.co/intfloat/multilingual-e5-small)、[原件 4](https://github.com/huggingface/sentence-transformers/blob/main/LICENSE)
- S3 OpenAI 官方历史查找、手动改名和导出：[原件 1](https://help.openai.com/en/articles/10056348-finding-your-chats-projects-and-files-in-chatgpt)、[原件 2](https://help.openai.com/en/articles/20001411-using-locked-chats-in-chatgpt)、[原件 3](https://help.openai.com/en/articles/7260999-exporting-your-chatgpt-history-and-data)
- M1 Microsoft 原生隔离与进程树：[原件 1](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation)、[原件 2](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)、[原件 3](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfileinformationbyhandleex)
- M2 Microsoft 用户级安装：[原件 1](https://learn.microsoft.com/en-us/windows/win32/msi/installation-context)
- E1 原 Bridge 冻结记录及离线中转只作证据/模式：[原件 1](https://github.com/eleancorleone-png/DistillFlow/blob/cc8dc25b8eabc488523fc61ba6724c98853685ff/experiments/chat-agent-bridge/FREEZE-20261210.md)、[原件 2](https://github.com/eleancorleone-png/DistillFlow/blob/cc8dc25b8eabc488523fc61ba6724c98853685ff/experiments/chat-agent-bridge/dot-relay-offline-v1/README.md)
- E2 RFC 8493 BagIt 清单：[原件 1](https://www.rfc-editor.org/rfc/rfc8493)
- E3 CAR R2 发布见证：[原件 1](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/candidate/R2/RELEASE_WITNESSES_R2.json)、[原件 2](https://github.com/eleancorleone-png/DistillFlow/blob/268b9d532c8a70dce601914e01899ac4eb11a38f/experiments/chatagent-runtime/candidate/R2/R1_R2.patch)
- E4 CPython argparse：[原件 1](https://docs.python.org/3/library/argparse.html)
- E5 CPython Protocol；不承担安全控制：[原件 1](https://docs.python.org/3/library/typing.html#typing.Protocol)
- E6 NIST 随机区组；CPython 单调钟：[原件 1](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm)、[原件 2](https://docs.python.org/3/library/time.html#time.monotonic_ns)
- K1 框架的边界与取消：[原件 1](https://docs.temporal.io/activity-definition)、[原件 2](https://docs.langchain.com/oss/python/langgraph/interrupts)、[原件 3](https://developers.openai.com/api/docs/guides/agents/running-agents)
- K2 OpenAI 安全防护与授权设计：[原件 1](https://developers.openai.com/api/docs/guides/agents/guardrails-approvals)
- K3 in-toto / SLSA / JSON 规范化：[原件 1](https://in-toto.io/docs/specs/)、[原件 2](https://slsa.dev/spec/v1.2/build-provenance)、[原件 3](https://www.rfc-editor.org/rfc/rfc8785.html)
- K4 GitHub required reviews 的限制：[原件 1](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews)
- S4 LibreChat schema / MIT（参考）：[原件 1](https://github.com/LibreChat-AI/LibreChat/blob/main/packages/data-schemas/src/schema/convo.ts)、[原件 2](https://github.com/LibreChat-AI/LibreChat/blob/main/LICENSE)
