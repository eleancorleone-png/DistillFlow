# DF6-W07-INSTALLED-RT-REVIEW-005 · 让已安装的 V1 候选复用离线回执审阅

固定产品 `5d5f83892dcbd5e3728c2a238041acb31fdd73ef`；004 R58 已在云端完成，下一任务不复跑它，不把形式验收当开发开关。不打开 W08 正式工作包，不做跨项目或真实来源操作。原仓、GitHub Actions Windows/Linux、零额外成本、原机仅最终 V1；不动真实模型/数据、OD02、安全门或正式状态。

只做一项集成：把产品中已有但未被调用的 R48 `distillflow/personal_rt_coverage_cli.py::main` 与 `personal_rt_coverage.assess_occurrence` 作为明确离线、只读、非授权的 `rt-review` 包入口。在已安装候选保留原有启动器隔离环境、受信包摘要和源码来源清单，明确将 CLI 与 assessor 纳入必需源校验；显式分派这一个入口，只对它允许 Linux，保留所有其他 Windows guard。沿用绝对本地的预布置可信只读输入及在包目录之外预先固定的 pin 文件，拒绝安装目录重叠、包内钉扎、符号链接和 reparse/junction 祖先，或明确拒绝无法安全验证的路径。不接受任意命令或数据传输；不增加 DB 读写、索引或封存，也不主张解决敌对路径竞争或来源资格。

实际验收：同一固定包在 Windows 普通用户与 Linux 非 root 下安装运行，复用 `tests/test_personal_rt_coverage.py::packet` 的公开固定合成 STOP（退出 0）、LIMITED（退出 3）、缺件或错摘要与混合发生（UNKNOWN 退出 1；外围输入安全拒绝可退出 2），另验包内钉扎、路径重定向和已安装源篡改的拒绝。混合发生的 case 须采用独立固定的各输入摘要才能测试上下文串包，其他篡改不得重算递交值。保留 `pin_provenance=NOT_VERIFIED`、`formal_accepted=false`、`independent_qualified=false`、`terminal_release_allowed=false`；真实 native loss、physical tokens 和 actual bill 不填，不扩大原单次 scope 或更改任何授权。外部验证只读 stdout/明确的输入不变及无握手或派发的所测范围，不能由摘要无变化推出普遍的写入或网络隔离证明。真实独立来源、正式 W07 及真实 W08 操作仍单列 HOLD。

本提示词以本冻结版本复核 A–F、013-P1 和 Owner 最新范围，单独记载已验证与未验证。若合法更新已经提供同样的安装行为，复用证据不重做；若安全 guard 不能重用，不为结果放宽。
