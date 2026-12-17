# DF6-W09-HANDOFF-COMMIT-CONSISTENCY-018｜交接进度与本人提交一致

仅 eleancorleone-png/DistillFlow。017 [工程回执及 A](https://github.com/eleancorleone-png/DistillFlow/tree/7850d2b98675e75f3b50c0d39858f2460a7ecf17/.handoff/checkpoints/DF6-W13-SELECTED-PRIOR-FIXTURE-ADVICE-017) 已固定，产品 `efc84de44a318dab599604f74bc90b146e7fc723`，[run 49940586659](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49940586659)，同包 SHA-256 `20f93233b92a8ffc891b014121174abba9f61077dbf8461c08a4d65e4812fa62`。本定稿及接续记录固定回读后核对最新 Owner 范围、AEM 覆盖差额、AGENTS/STATE/NEXT_TASK；前置满足按 C §13 从上述产品另开 018，否则只挂起受阻部分。继承 A–G、核心哲学、PRD V1.0、013-P1/P2。动态 Extra，关键判断和冷审优先申请 Astra 6.3 High+，实配不明记 unverified。仅 GitHub Actions Windows/Linux，零原机、零新增支出。

**唯一目标。** 让安装版 W09 重开与 W12 选中进度不再把缺少本人提交凭据的记录当作成功。先用公开合成夹具正常生成交接、独立保留 stage 返回的 pin，在测试副本仅缺失 result 对应的本人 command，固定旧版 status 与工作台实际输出。旧版只验 history 的事实见 `distillflow/state.py:528–556` 与 `fixture_handoff._open`；运行红灯仍待证。若现行版本已拒绝且无同类实证，不为达标另造缺陷；按 E.15 记录反证与最小结论。否则在现有 W02/W09 边界修根因，不改 schema、写入协议或另建账本。

**实现约束。** 复用当前锁、受限/关闭拒绝、读取前后授权及 `_w09_history_records`。一个参数化 SQL 语句内一致读取同项目、同任务 stage/claim/result 三个精确 history 键和当前主体对应的最多三个 command 键；识别双向缺项，不能内连接吞掉孤项。record 无主体列；无本人对应命令时只取存在标志，不向应用返回正文，不查别人命令。双空仅初次 stage 可创建，已有阶段必须是完整前缀；单边缺失、乱序、冲突、损坏均拒绝，不回退为较早状态、不补写或重派。直接读取无法归属的 stage 与不存在/错 pin 对外同为 `HandoffDenied("FIXTURE_STAGE_BINDING")`，不得借错误透露他人记录。本人损坏与撤权保留既有受控 StateError；不吞意外工程错误。

逐阶段按 `State.submit` 核对规范有界 BLOB；history 仍限 8192 B。command.result 仅含精确键值 `authorization=synthetic_fixture_only`、`evidence_ref=该键`、`revision=严格正整数且非 bool`。重算 `digest(canonical({"kind":"put_record","payload":{"category":"history","id":该键,"body":该阶段正文},"expected_revision":str(revision-1)}))` 与本行 request_hash 精确匹配。阶段 revision 严格递增，允许无关提交间隔，不要求等于当前项目版本。保留外留 pin、绑定源另一次定点读、意图/请求/claim/result 原完整校验、幂等与竞争 CAS。只证明本地两表一致；非跨查询原子快照、独立来源、整库抗回滚或双侧同时缺失检测。

**实装验收。** 同候选同包 Windows 普通用户、Linux 非 root，实走安装 SDK 的 status、已有交接回读和 `read_workspace_summary(selected_handoff=…)`。保留 SUSPENDED/VIEW_ONLY、HOLD_NO_REPLAY/CHECK_MANUALLY、FIXTURE_CONTINUED/NO_ACTION，失败统一 UNAVAILABLE/NONE，原白名单与 legacy 无正文元数据读取不变。覆盖双向孤项、错误摘要/回执/类型/顺序、合法不连续版本、同项目异主体、错项目/pin、撤权、绑定源及无关损坏；保留丢确认、并发只评估一次及全量审计原红灯。区分前置造数与被测读取：后者不调 W05、不写持久状态，观察 revision、变更计数、文件和适用副文件、调用计数。同步精调 `tests/test_fixture_handoff.py`、`tools/check_personal_cloud_w09_precise_history.py` 与 `tools/check_personal_cloud_w12.py` 的 SQL 授权列、精确绑定、异主体拒绝标签和提前拒绝时零源读断言，不放宽为任意查询；保留 012 旧 blob 对照与 015 语义负例，防止只测到新摘要拒绝。

跑适用统一回归，分报通过、失败、平台跳过，归档固定提交、包、run、前后证据及限制。无真实数据、模型、业务网络、跨项目运行、部署、OD02 或正式试验；不晋级 W07/W09/W12/V1 或阶段七。按 A 八维自评及新席独立冷评对比近两轮，B 按触发，C 双席接续，优先 AEM、冲突检查及远端固定回读。
