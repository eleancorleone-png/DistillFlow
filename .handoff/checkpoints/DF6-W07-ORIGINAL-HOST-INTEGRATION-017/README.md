# R17 原机集成与验收攻坚

原机接通后，在新建隔离目录重建 R16 的 232 项固定输入和确定性源码包。未覆盖原工作区；未做真实采集、登记、旧尝试重试、角色部署、改 ACL 或切槽。**本轮正式验收新增关闭 0 项。** Owner 执行授权已覆盖本轮；技术资格、原环境及合格独立证据仍需分别证明。

| 线路 | 本轮原机实证 | 仍欠的实际条件 |
|---|---|---|
| 统一原机接续 | 固定包重建并回读同哈希；短 C 盘临时目录内 31 个分组与 R16 完全相符，新增的固定重放入口也在同机复跑 31 个分组，并拒绝临时目录与源码重叠。既有无作用的共享保留日志回归另过 10 个检查。 | 检查覆盖普通夹具，不能证明真实槽可切换或旧入口已被隔离。 |
| FILE | R15 正计数 4294967295，经 E1/E2 与普通文件隔离链，在原机 native 夹具验证；旧 exit 22 保持语义，disabled writer 只编译链接，未运行。 | 当前授权签发/撤销、真实保管与保护独立读回仍待实际资格及绑定；正式案须同代真实 STOP、对象持续、EOF 和正 LogBuffersLost。维持 HELD。 |
| Q01 | 在原机找到并核对历史私有 q15/q16 声明及 guard 输入；旧 provider 单独语法通过，新增六项按精确头文件的 MSVC 类型断言通过。临时真实 SQLite 的同开 VFS/长路径也通过。 | 找到声明不是现行受保护工厂链接。真实 G16 配置、guard 所有者、获准发送与独立物理计量未成立。 |
| Q02 | 原机 Win32 普通工件有界路径 9 项；7 个合成恢复分组随统一回归复现。 | 9,631 B 不代表真正 ETW 总作用量；还需原生作用前硬界和崩溃后同代保护 STOP 及独立证据。维持 HOLD。 |
| Q04 | 控制器适配件、旧/新控制负链、观察 no-entry 组件及 16 个普通库持有测试、6 个普通退出观察测试原机复现。找到旧机 `Q04LeaseN1`，仅比较新鲜描述，不是权限提供方。 | 原机执行端未编译：固定版公开 libsodium 依赖原机和云端的有界下载未取得合格字节；R16 托管负链不能补记原机。未取得三角色无桩可发布正链，受保护真实租约、一次作用栅栏、登记读托管和真实信任未证。旧案 UNKNOWN，不运行 NC05 / Candidate。 |
| RT | 原机真实 Windows SDK 编译/运行严格模式和时序候选：37 通用、17 原生夹具。 | 不是活 ETW 自然排空。真实控制者/消费者/独立观察和正 RealTimeBuffersLost 需要实际资格和证据。 |

第一轮 D 盘深层临时目录在 FILE 遇到间歇性 SQLite 写入失败；原始失败保留。改为短 C 盘隔离临时目录后，同一固定源码全量通过。两盘各 24 个新建普通 SQLite create/read/update 均成功，**不能把根因归给 D 盘、文件系统或 SQLite 版本**。Q01 第一次 ABI 夹具混用 Winsock 头文件，修的是本轮夹具的包含顺序；旧源码未改。没有真实尝试重跑。

- [原机接续机器回执](original-host-integration-receipt.json) · [回归记录](regression-results.json) · [精确工程增量](engineering-delta.json) · [角色状态](role-binding-status.json) · [逐项剩余缺口](remaining-engineering-gaps.json)
- [强制固定包并隔离临时根的合成回归入口](Invoke-R17OriginalFixtureReplay.ps1)：将 R16 归档的 `offline-replay/` 和固定 `dev/`、`file/` 按原方式并排准备，先按 R16 指南生成源码包，再在原机用可信 Python、PowerShell、Node 运行 `-ReplayRoot <隔离回放根> -ScratchParent <分开的短 NTFS 目录>`。不安装角色，不改旧目录。
- [Q04 历史决策更新](q04-history-resolution-update.md) · [最小裁决卡](owner-minimum-decision-card.md) · [独立复审](independent-review.json) · [八维评价](self-assessment.md)

离正式验收最近的是 FILE，但还没取得真实角色和采集资格。**Q04 真实保护提供方、Q02 原生硬边界仍是重大工程障碍**；不能把剩余工作归为简单复现。未来如需 Q04 附款，只在独立隔离实证充分后提交，不重复申请本轮执行许可。
