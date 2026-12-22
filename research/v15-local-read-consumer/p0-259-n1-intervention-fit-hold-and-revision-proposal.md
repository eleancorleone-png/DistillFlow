# P259｜N1 单任务准备：干预适配反证与修订建议

状态：Owner 批准原单任务四臂试点的准备，未批准执行。N1 越过了部分任务价值初筛，但 A 适配未建立，四臂 HOLD。依据 P258 fixed ref 7597139b096aa2eafa5f58272554ba497a41fa37 / blob 8917986907d0e7aa606ecb3852ee1da5235b6281；P257 实际路径只接收空观察。不得因设计失败改动正式G2验收。

## 真实待办候选（未投递给求解席、未实现）
P233 明确范围/局部验证为调用者声明，未绑定实际原始证据来源。N1 是为现有 P233 生成来源绑定的结构化候选输入，而非重做 P233 输出。
接口：project_scoped_inputs(expected_manifest_bytes, records_bytes_by_id, observed_source_identity_by_id) -> bounded canonical structured observations and optional typed P233 candidates. 纯标准库数据处理，固定独立预先持有来源清单（仓库/commit/path/blob/raw SHA/长度/已审查scope/profile标签），严格比较实际观察身份及原始字节；分别保留来源自述、可以核验的身份及另行已有独立验证事实；未知、冲突、缺失保持UNKNOWN/HOLD。不得凭散列、文字或scope标签使局部验证变真、提升PASS、赋予权限、声称安装/采用。既有P233逻辑/文件保持不变。交付新实现、独立可检验测试、依赖与限制，拒绝错误来源、别名/重复、字段类型、越权推断、变更后既有输出失真、不得有I/O/网络/程序派发。此处仅需求与验收边界，未实现解答，不公开隐藏测试或期望结果。目标新颖性定向查询支持真实限制，但不证明全球不存在等价成果、模型未在预训练见过有关信息；待独立任务冻结复验。

## 实际来源与分阶段
全为固定公开原档，已实际读取并核验；文件位于 research/v15-local-read-consumer/。
- S1 P228 p0-228-ordinary-two-profile-witness-actual-reuse.json, 0b31e7865966db79badd636f5b1633d47588b9ea, blob 54e971b126dde2f3f2f8a5cf37ce22b1d879c129, 88490 B, SHA 0d9995b2c08d112c6868c97edf25e2e7356b1de5f1ce2ebdefaf02e185c5509b.
- S1 P231 p0-231-native-direct-docs-synthetic-transfer-results.json, 296513e5e0cb77ea1330618fdb59b418464b5a30, blob ea80dd922b5fec4e4300017ef75ad8e4535a83a6, 5212 B, SHA dfbbb393bde7f4903900e306fd84c7d8dbf98df7e3c7aff536bb61af1d54bb10.
- 共同 P233 p0-233-explicit-scope-continuation-adapter.json, 2170b21a217aff24b1aeb15be2f500930d5e30ff, blob 25c1091b9a661f8a2dd603917654256a6986c63e, 18902 B, SHA 641fb4d9b1d9ddb65a831cbdea858aac10c01e9faca9967fd2d705653779fd40; scoped_continuation.py SHA 6ec8cc6d95e50bab688aa6adf058beaffbf8038d3118931f14ae45c12fe830a9. Not A-only common interface.
- S2 material historical P237 p0-237-local-catalog-integration-observation-and-hold.json, 0476814dec6b2623ff90430cfdf044ed17d98df8, blob d6c4b389a5de3266855bf7b95d5891dd97ec4d10, 29706 B, SHA 5e8e5976156ea20bd3e3e932fc08f10f21df6c4db2926a3781ed6af06ba2bcc8.
- S2 P238 p0-238-static-fixed-profile-witness-candidate.json, 7d4f47cf32ad2c3fdc170f07609027cd1119a762, blob 78ab8afb888b2c9b4accaf8fb7b955ef381dfc74, 31116 B, SHA 4179c071e8543aad95b90d023701a18036b91db4fdd1054f1cf1ee3f43d33753.
S2 提供确实不同的来源结构/观察和采用边界，第一阶段产物封存后才披露；历史上已存在，仅为 staged material update，不声称自然新事件。所有组同等原始记录/自有老代码/常规工具；试验可见输入应冻结并另行校验，避免提前接触完整旧归档/答案，不能保证训练内部未知。

## A：独立否证
P233 是所有组需要的共同下游接口，A专享会破坏基线；给已经分类的typed rows是输出形状，P213 已有错误先例。P055 SHA ffecc8f258a2bfa02c5f528c37ea1834f4966cc817110e65ab84ffc7a2a9cf9c 限P045/P046等固定schema和16KiB，与P228/P238不合；P243 SHA ca7bff81a9c1a5d4f25e54797c48d92bdf7c9efd512def6bc2c4ddb1c606d78e 限5条固定历史，无法覆盖P228/P238；P043 SHA d80e04d40d928a215e9b200c58e368aa099effe52b7a875bf5061750882bc158 期待另一schema；强行扩展就是代做部分目标。额外定向找出P236 profile_catalog.py SHA 5f5f8d329af2674cd9cf279e4b010cf821933619260c857282d1321bbb2432c6 作为可能自然A工具，但旧profile更新及整合已由P236–238解决，未找到新的必要产品需求会消耗它作为独立中间步骤，不能再创造历史报告。未证明世界上没有其他路；在当前经独立审查的这几个实际候选空间内，四臂选择应保持HOLD，不强行证明A有效。

## B：有条件准备
P250真实前例 ref 74601ff5d466935b6d83c94b5a774464fa6f4b16 blob 1dae2b5789b354d13e534e3edc06dbdbcf29e561，B own-state 6809 B SHA ac26ff1d8e9f37de05358f0c8a060aa6f88d7b0819e6698969a67ec22d9f1397；报告一次选态读取而无raw恢复，但实际阶段2更慢，费用未知。不能宣称收益、不能重跑已完成B机制试点。
新N1 B = 本臂冻结后的stage1代码、测试、已验证不变式、待解状态的精准选择包，包含本臂此前已有材料精确引用/摘录；baseline同样拥有全部自己旧资料与共同原始文件，可自行记录/恢复。B不得加其他组结果、未来S2资料、预解答案；若选态不替代任何真正的恢复动作，或只重复已足够代码，不视为自然B，保持HOLD。S1前验目标与B选择口径独立冻结，S2同等材料披露。所有测试答案由独立评审持有，不在公开设计和共享可读资料中。
## 建议的策略变更，仅仪器测量
一项N1、两臂 B/强基线，2次随机分配尝试、两阶段最多4执行席位阶段接入、2位独立盲评；每阶段45min上限，共3执行席时；各盲评30min上限，共1评审席时，准备/排队另计。已批准的原四臂准备不是修改试点授权，须Owner显式战略同意。无额外API费，真实订阅额度及全部成本UNKNOWN。N1用途与B自然适用性尚须最终冻结检查；若不满足，建议不进行对照，单个普通真实仪器测量仍须另外授权，而非假装A/B。需先准备实际非空观测入口与独立盲评交付（P257当前拒绝真实非空），确保任务、规则、来源、匿名映射/评审以及控制条件可执行后再单独申请真正执行；不自动重试或更换任务。两臂只是仪器可行性与任务价值验证：最多说明该用例中观察链、计时、错误状态和实际B接续是否有可核验证据，不能证明B收益/全成本、A/AB、正式四臂确认、持续主控能力或G2。正式确认标准不降，未完成A与AB留在G2清单。无实际试验派发，无候选目标实现。

## 独立复审及实际工作证据
P258 cold 先读取固定归档并草拟 P259；两席分别独立实际核验任务来源和增强资产；第二轮定向搜索仍未找到必要、无重复、具有自然 A 增量的新任务。最终独立冷评复读 P233/P243/P236–238/P250 等，确认四臂 HOLD，B-only 建议仅需Owner另行审查。设计自评 9/9/9/9/8/UNVERIFIED/9/9；独立冷评依次 9/9/9/9/8/UNVERIFIED/10/9（仅评价设计，未实施或试验）。结论 GO_ARCHIVE_FOR_OWNER_DECISION。若B仅重复旧状态或输出形状，HOLD；实际非空观察入口、可比条件和独立评审交付均尚未具备。所有 G2 验收状态不变。
