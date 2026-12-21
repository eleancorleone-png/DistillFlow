# Independent final review

acceptance_design: GO only with substantive difference rendered and flushed before a fresh challenge and exact originally reviewed observations held or compared thereafter, including byte-identical object replacement. Two independent CLI invocations using only a digest are insufficient. Preserve actual guard, expiration and publication semantics.

仅用 Windows/Linux GitHub Actions 合成数据。复用 163/164 原有真实 guarded review/revise 和 165 双留存边界。新增显式 Windows 普通账户离线模式，限同一已选私有项目；独立传入原稿留存 binding 和修订源 SHA，旧两步入口不变。本轮不保存核验结果，不放宽授权，不创建票据文件或服务。
先显示并刷新足以作决定的实际对比信息（原稿/修订草稿、已确认要求差异、角色/范围、UNSENT、只新增一份修订），不输出原核验结果正文。实际 review_sha256 仅在此次会话内传递；展示后才给一次专用域分离的明确修订挑战。无明确确认、坏输入、EOF、超时、已占用或变更均不写，不自动重评或发新挑战。
保持或重新确认展示时的项目 seal、原稿 lineage、留存原件与对象身份、修订源身份与预期字节及 review 摘要；不得接受确认中途同字节替换。保持原 guard、截止点及 no-replace；可能已发生副作用时 UNKNOWN，不重放。
CI 最小正反例：先显示/此前零写，一次正确确认后仅一固定新叶且先前结果不变；错误/EOF 无写；相同字节替换旧结果和修订源变化拒绝；晚读取过期和 staging UNKNOWN 核验；旧显式 pin 路线与双布局不放宽。便携与原生证据分开。不能可靠复用同次守卫则 HOLD，并保留旧流程。无真实模型、数据、原机、外部存储、费用、发布或正式验收。
