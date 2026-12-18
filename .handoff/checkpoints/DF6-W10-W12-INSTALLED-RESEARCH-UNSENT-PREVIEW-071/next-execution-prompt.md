# DF6-W06-INSTALLED-CLARIFICATION-EDITOR-LOCATIONS-072B

Clause C：PASS_AFTER_REVISION，仅限现有 Windows 普通账户实装 037 的交互控制台显示。固定 canonical 68b9582620a226f18c24832d3f30d8ecdc609c6e；产品父提交 4c28c229e75799d38112ec14b37eff2f7472146b。047 首用留存范围冲突继续局部 HOLD；不续做 071 研究页。041、053 与其他历史 HOLD 原样，正式验收增量为 0。

静态证据：固定产品 distillflow/selected_preview.py 的 _parse 在 _checked_scope 前调用 check_task；_run 的澄清结果只有状态、理由、bit 和 UTF8_ZERO_BASED_HALF_OPEN / ranges / truncated，main 经既有 _emit 一次输出，_emit 已区分交互 stdout 与机器管道。_confirm、_private_home、_prepare、_preview 在澄清返回后都不可达。distillflow/edit_intent_preflight.py 的共享 report_clarification 也有独立 JSON 形状；不得扩展它或 ClarificationRequired，不得改变 _run 及任一 stdout JSON 的字段、值、顺序、编码、分隔或退出码。没有证明全仓不存在外部严格 JSON 消费者，故所有机器路径保留字节级兼容，不靠枚举消费者豁免。

唯一变更：借用现有 selected-preview 的 _emit/main 控制台分流，仅当 stdout 和 stderr 均明确是 TTY 且结果为 TASK_CONFLICT 的 CLARIFICATION_REQUIRED，在旧 JSON 之后在 stderr 显示单独的简短 ASCII 人工说明：以传给 --task 的确切字符串为参照，显示已经验证并公开在结果中的至多八个 byte range 对应的行列，提示用户自行修改 --task 后显式重新调用同一入口并完成新的当前确认。不要指向 --source 文件行号，不新增模式、参数、协议或机器字段；任一流重定向、TTY 不明、解析不一致或无法精确投影时不显示。诊断输出失败不重发、不重试，也不改变原退出码。除已验证的有限 argv --task 外不读任何文件、不打开项目、不输出任务原文、路径、哈希、批准信息；既有权限与拒绝优先级不变。不复制 scope/preflight/JSON 渲染逻辑；如果无法绑定到原检查的同一 --task 或现有安装渠道无法实际展示/验收就局部 HOLD。

坐标：对原始严格 UTF-8 不标准化、不二次解码 JSON、不移除 BOM；原来零基半开字节范围仍唯一权威。人类辅助投影的起点和排除性终点均为一基行和一基 Unicode 码点列；CRLF 是一个换行；按照现有 intent._fields 也承认独立 CR/LF；CRLF 中间或 UTF-8 序列中间没有可投影坐标。不将制表符当编辑器展开宽度，不宣称等同 UTF-16、字素或视觉列。输出只显示坐标及下一步，不复述输入；保留原 truncated 语义，不扩展展示范围。

复用现有 CI 作业、公开合成夹具、安装与回读链。不新增 job，不开旧机、不调用模型、外发、使用真实文件或付费。Windows 普通账户用固定旧安装包和新候选包对照：同一固定公开任务文本 Goal: x<CRLF>Conflict: 中文😀（没有终尾换行），预期原字节半开 [19,29)，坐标 2:11 到 2:14（终点不含）；用安装入口证明双 TTY 人工可见、至少一个流重定向时无新 stderr 且 stdout 单行及退出 2 完全相同，普通无冲突和其他拒绝不变。澄清前实际证明没有发出确认、没有读取选中文件/工程、没有创建预览或项目目录；隔离测试验证选项解析后不碰 _checked_scope/_metadata/_confirm/_prepare/_preview。另以公开修订任务、独立新调用和当前确认生成旧 UNSENT 同态结果，不自动重试或转移旧批准。覆盖 LF、独立 CR、EOF、CRLF 内部及 UTF-8 内部不投影，工具层测试不能替代 Windows 实装人工显示证据。Linux 非 root 实装保留平台拒绝和不输出定位，不宣称 Linux 支持 Windows 工具。固定产品父链、测试见证、已有物料和使用局限；无法证明显示、兼容或用户收益即 HOLD，不以文档或注入 TTY 的单测冒充实装。

以上是静态修订后的工程提示词，不是实施、启动或授权扩张。
