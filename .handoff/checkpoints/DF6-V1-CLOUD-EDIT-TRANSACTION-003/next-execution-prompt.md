# DF6-W07-R58-NATIVE-READONLY-CLOUD-004 · 补齐 R58 原生只读证据

固定产品 `5d5f83892dcbd5e3728c2a238041acb31fdd73ef` 与 [003 云端结果](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49922355006)。复用 `12204509824ddd79dac4d32fecbc296b570e2a07` 的 R58 原版源码、固定构建工具/脚本、PE 核验和 003 GitHub-hosted Windows 普通账号隔离 harness。唯一目标：在云端跑出原版 Win32 控制台符合同一只读性质的证据，不重做产品预览、不造历史结果。仅 GitHub Actions Windows/Linux、零额外费用、Owner 原机只在最终 V1、真实模型/用户数据/OD02/正式阶段一律不启。保留 A–F 和 013-P1 原判据。

1. 检查是否已有等效动态证据；有则复用。没有则构建并固定两个 stock PE 及构建锁，记录 source/PE SHA。该程序是控制台应用，必须无参数启动，真实控制台 `ENABLE_LINE_INPUT`，按提示输入路径、外部固定 64 位摘要和结束 Enter。先短时验证真实 console（普通身份 worker 分配 console 后 `WriteConsoleInputW` 及读取屏幕缓冲区，或证实等价的 ConPTY）。不能证明 stock 语义则 `BLOCKED_CONSOLE_OR_POLICY`；不可改 PE、放宽 OS、用管道裸退出 2 冒充实际拒绝。
2. 管理侧在 Runner 实际 Program Files 的原版 Authority/Custody 根配置**合成**布置与真实普通令牌，独立测试进程先计算并钉扎固定清单摘要；关闭布置的写句柄，普通账号不重算，不改数据。核对实际 SID、非管理员、启用的普通完整性与无仿冒，控制应用权限；以非变更的写入/删除访问请求见证拒绝，核对输入与 ACL 前后不变。同 Runner 两进程不等于正式独立保管。
3. Q01 一项真原生正例须屏显 `FILES_MATCHED_REVIEW_ONLY`、rc=0 和三份摘要；分别错 SID、外部摘要、证据摘要与路径做单变量拒绝，须屏显 `HOLD_NO_QUALIFICATION`、rc=2。除非有独立分支观察，不把统一 HOLD 解释为已测到内部具体分支。每场限时，保留屏显和令牌的外部见证及清理结果。
4. R51 仅 stock 负例：保留内置历史钉扎、原件明确不存在，应 HOLD；分别尝试合成钉扎也应 HOLD。不读、替换、仿造或上传历史原件。范围只到原生工具；若无需或无法再做，不把合成正例当历史 R51、真实 Q01/Q04 独立证据、FILE 窗口、正式 W07 或 V1 放行。

归档固定源码/构建/PE/测试清单 SHA、运行/作业/尝试号、真实屏显、ACL/令牌、失败及冷复审。条款 A 独立评价，条款 C 复审回读后续。作为同类风险更低的备选保留现有 Q03-RT 离线 staged 回执能力，但本轮不另起 launcher 扩展；不再增加没有运行用户价值的重复预检。
