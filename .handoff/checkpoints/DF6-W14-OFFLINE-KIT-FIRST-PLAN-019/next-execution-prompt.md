# DF6-W12-INSTALLED-HANDOFF-REVIEW-020 · 安装后先看交接，再决定是否继续

**目标。** 让普通用户在同一个已安装入口亲自看到暂停、取消或批准一次离线交接，再看到实际结果。推进 PRD V1.0 FR-06/12/13 的合成集成。018 已验证 W09 记录一致性与 W12 只读投影，但 QUICKSTART 仍要求可信 SDK 调用者自行持钉，启动器无此命令。只添状态打印、复跑 SDK 检查或重包 019 均不算交付。

**基线。** 原仓 eleancorleone-png/DistillFlow，019 工程及 A 固定 `b8405564fa0facfcbd2b46c30ba281a719734c6e`。从 019 工具提交 `34947ac876100fa2a86abc3b5ae93d0cb9677ca3` 派生独立 work 分支，保留 019 成果。其 run 49944087609 只证外包首用，未上传发布；内包仍为 018 `31ac838cacb3a1d3cde8ea256638b0f2bfaa145a`、0.16.0、run 49942230076。本轮改产品，生成新版本、新包和新证据，不沿用旧摘要。按 .handoff/AGENTS.md 继承 A–G、核心哲学、013-P1、005 的 013-P2；AEM 辅助定位，核 dev-handoff 增量、STATE/global_state、NEXT_TASK、Owner 决定和定稿回读。满足 C §13 后直接推进，按 D 并行入口与独立见证，E 允许有据纠偏。

1. 在 `preview/launch.py` 注册唯一新动作 `handoff-review`，同步两层白名单、来源核验、打包及 QUICKSTART。普通用户 Python 3.11+ 以 `-I -B -S` 运行；仅新增动作在 Windows/Linux 可接有界标准输入，旧动作 DEVNULL、平台限制、doctor 不导入产品和隔离规则不变。指南给出新私有目录、实际命令、写入范围、停止点和留存位置。只在声明的可信私有工作区内排他新建隔离目录与固定库，拒绝复用、覆盖、链接或越界；不接受外部项目、数据、任意文件/端点或代码，不调用 shell、Git、网络或模型。
2. 复用 `tools/check_personal_cloud_w09.py` 的固定公开样例、fixture-src/fixture-alpha → fixture-dst/fixture-beta 对应完整身份及零成本上限，不把 CI 脚本或预制批准带进产品。W02 State + 当前单一 FixtureAuthority 写入 PUBLIC_SAMPLE，调用 W09 stage；直接独立保留返回的 stage_sha256、请求与主体/项目/任务绑定。关库，同进程同权威重开，实调 `read_workspace_summary(..., selected_handoff=SelectedHandoff(...))`。W12 只投影，不改 VIEW_ONLY、不从库反算可信钉、不恢复授权。仅真实 SUSPENDED 才提示；另以可信固定参数披露任务、两端模拟身份、仅目的端一次 Echo、零费用、本地写入和取消方式，先刷新输出再等选择。
3. 默认不继续。仅接受一次、限长限时、严格匹配本次动作与完整阶段绑定的明确确认。固定夹具的阶段摘要可能跨次相同，加入本次新鲜挑战值；拒绝旧答、通用 yes、命令行批准和重复选项。取消、EOF、错答、超时、输出失败均停止：允许已披露的建库与 stage，不得批准、claim、求值或写结果。确认后复核当前授权、绑定、期限及仍暂停；才创建仅绑定本请求、唯一目的端、现行策略、有效时间窗、零上限的 W05 RouteApproval，配有效 Qualification，至多调用一次 W09 continue_fixture。重开同库，由 W12 只读复核 FIXTURE_CONTINUED 或实际状态。拒绝、冲突、异常、回读不符一律保守停止，区分 UNAVAILABLE、HOLD_NO_REPLAY 与未知；不猜成功、不重试、不自动清理 HOLD，不泄露正文、路径、原始输入或异常细节。
4. 沿用 Cloud V1 candidate integration、标准用户见证链和 W09/W12 回归。标准 Actions Linux 非 root 与 Windows 已验普通令牌，从仓库外同一经独立摘要核验的新安装包实走启动器。交互见证必须先读到暂停才回送当次确认；独立核库中阶段、claim、结果及不变原件，配合测试层真实求值计数和故障注入，证确认前及拒绝均零、成功恰一、claim 后故障无重放。覆盖撤权、错钉、旧答、坏输入、超时、安装源漂移和旧命令隔离；勿加产品测试后门。留存新提交、包摘要、run/job、通过/跳过、失败修复和局限，缺证按影响 HOLD 并给最小恢复条件。

仅合成，release=false；不代表跨进程授权、真实模型切换或强弱比较、完整 W12 回环 UI 或正式验收。保留 U 门、E03/E04、W07 HOLD/UNKNOWN 和阶段七边界。无原机、OD02、新增费用、部署或发布。按 A 八维自评及新席冷评、B 条件触发、E.14 短评、F 导航和 C §§11–14 办理工具指南、公开安全归档、冲突检查、固定回读及两席续接。
