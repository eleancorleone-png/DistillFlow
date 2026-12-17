# DF6-W06-INSTALLED-EDIT-INTENT-CLARIFICATION-021 · 在离线编辑预览前澄清显式冲突

**目标与基线。** 把已有 W06 判定接入用户实际安装的 Windows `prepare` 和 `preview`。020 中两路都把 task 直接交给 R36；等 CodeEdit 追加编辑指令后再分析，会把原本完整的结构化输入变成不透明混合文本。只补这个缺口，不重写解析器或新增工作流。

原仓 eleancorleone-png/DistillFlow，020 工程归档 `8c0445f7061f6b008d92ff24feb39b6897ea6f9f`。从产品 `1ab554a65ecdcaccf7cabbeba8e517db70160df2` 派生独立 work 分支；run 49945783339、0.17.0 内包 SHA-256 `9b5b0ee8e1cc7cba914e5c8edcf87f84569b59019f9652fcde386cf4f9f1517d` 只作旧对照。按 .handoff/AGENTS.md 继承 A–G、核心哲学、PRD V1.0 FR-02、013-P1 W06/FR-02-MAIN、005 的 013-P2（14.candidate，不改 W01–06）。AEM 定位后核 dev-handoff 实际增量、STATE/global_state、NEXT_TASK、Owner 最新范围与定稿回读，符合 C §13 才开工。Dot 主责，按 D 并行入口实现和独立见证，按 E 有据纠偏；关键判断优先申请 GPT-6.3 Astra High+，冷评优先 Extra High，实际未知记 unverified。

1. **共享薄适配。** 只取已校验的原 task 字符串，以严格 UTF-8 字节实调 `intent.Source.capture` 和 `render_intent(representation="auto")`。不分析 JSON 转义拼写或拼接后的提示词，不 trim、改行尾、去 BOM 或归一化。仅按现有 W06 全文语法处理 clarify（Goal 起首，Ambiguity、Conflict 或同对象 Requirement 的字面 Do / Do not）；空白、非字符串、非法编码、超限沿用拒绝，不当澄清；分析异常、未知模式或 direct.payload 与原文字节不一致保守停止。direct 原样走旧链，保留追加指令后的 8192 字节上限和所有原检查，不渲染替代请求。
2. **把关次序。** `personal_prepare_cli._prepare` 保留主项、依赖参数、显式批准及平台门，随后在 _engine、建目录、FILE 初始化、批准消费与交付前判定。`edit_cli` 仅 preview 在原参数/重复项、受限读入、严格 spec、独立 manifest 核对及适用 accept 成功后，对同一次内存解析的 task 判定，早于 FilePersonal 构造、LocalContext、计划、请求及输出文件。先验失败不得返回澄清位置。manifest 只绑定目录，不证明 task/target/required 获批；依赖快照的范围检查仍在原处，不能声称已前置。保持 fixture 精确准入；不改 CodeEdit SDK、send/reconcile、旧回执恢复或启动器权限，不加跳过开关。
3. **最小可行动反馈。** 两入口命中均退出 2，仅一条限长 JSON：`status=CLARIFICATION_REQUIRED`、`authorized_dispatch=false`、固定动作（核对标出位置、明确后重新准备）、原 task UTF-8 零基半开字节区间，限条数、截断明示。不得代选、重试、写入或产生预览；澄清时两输出流及公开日志均不泄漏正文、路径、标识、摘要、IR、异常详情。QUICKSTART 给出公开例、定位方法与修正后显式新操作，保留旧证据，不原地改旧 spec；不声称持久保存被挡原文。
4. **同条件红绿。** 仅标准 GitHub Actions；复用原构建、校验、普通令牌和安装见证链，生成新版同一候选包。Windows 普通用户从仓库外以 `-I -B -S` 实走已安装 `preview/launch.py`。从固定提交重建或取回旧包并核对旧摘要；以明确批准的公开合成源、依赖与另备任务，在独立新目录证明旧版冲突仍 PREPARED、PREVIEW。新版相同输入新工作路径 prepare 不建目录；对原封未改的同份旧 spec、实际快照和独立留存清单钉 preview 不生成或覆盖输出。结合测试层调用计数证未触达上述后续操作，不把目录缺失当零调用证明。不要改固定 half 样例任务来冒充合格 fixture。
5. 独立预期覆盖三类命中、重复与反序、中文多字节值、CRLF、截断、清晰结构、普通中文和未知/混合语法原样直通；核误触漏触与字节位置。单源和显式依赖清晰任务各在同一不变快照和目录钉下逐字节比对新旧请求及预览，另验新 prepare→preview。回归错钉、坏 spec、缺批准、重复参数、两档固定 fixture、安装完整性及历史离线对账。Linux 非 root 验同包安装与适用语义回归，保留 Windows 专项跳过；缺对照或原生证据按范围 HOLD，列最小恢复条件，不以 mock 替代。

仅公开合成、release=false；不接真实数据/模型、外部发送、付费调用、原机、OD02、部署或发布。不据此宣称通用自然语言理解、所有发送路径受控、FR-02 或 V1 验收；保留 W07 HOLD/UNKNOWN、U 门、E03/E04、冻结实验和阶段七边界。固定新提交、包摘要、run/job、通过与跳过、失败及局限；按 A 八维自评和新席冷评、B 条件触发、F 导航、C §§11–14 工具指南和 AEM 优先归档，非强推核父与远端回读，区分工程/归档状态，依序办理回执和两席续接。
