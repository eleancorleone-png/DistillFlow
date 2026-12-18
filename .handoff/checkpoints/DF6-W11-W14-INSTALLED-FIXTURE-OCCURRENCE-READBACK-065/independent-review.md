# 065 条款 A 独立终评

结论：PASS（仅限双平台安装后的固定公开合成发生项离线核对）／CONTINUE。八维按现行顺序：9/10/8/9/8/9/9/8。与 063 的 9/10/8/9/8/9/9/8、064 的 9/10/8/9/8/9/9/7 对照，最近两轮不支持持续下滑或轮换／退役建议；但重复配置造成的晚失败仍应记入交付成本。条款 B 不触发。

固定独立 C：`2f6b2e2ade83162f4c1d743356f0dac03d01ac2e` 的 064 检查点接续提示词。产品 `ccfecd6a62ef6614d8b5e23ffe045c082daaff73`，沿用 064 基线 `7c4b5fa5ced23a6d710d826f7c1707e1b0342988`。0.57.0，87 文件、1005642 B；两 OS 同一安装包 SHA-256 `993b8922884f5c93d4c04402ba0ad8c0ba49a10e4bf38c6c58ef65f2f526b06d`。

实质能力：新进程可用 `fixture-occurrence-review --bundle-dir ABS --pins ABS` 只读核对这一次固定本地合成调用的四份原件；不用启动生产者、回放 Echo、重观测、重封存或读取项目状态。pins 从证据目录外单独选取，带独立预期发生标签，不从候选数据学习。复用原本的受信本地 staging、限长稳定读取（pins／候选分别 ≤4 KiB、目录／观察各 ≤8 KiB、正文仅允许固定长度和固定内容），先校验原始字节 pin，再严格解码严格 schema；拒绝路径重叠、别名、硬链／重解析和非本地边界。封存目录必须为既有 W04 规范字节、恰好一个目标事件、无冲突；与 W11 共用原有两侧对账，并调用 R40 原有检查。额外零重复原始观察要求只加在此窄入口，不改变旧 R40 去重语义和 W04 live 锁。成功只返回有界固定状态，保留 `origin=UNVERIFIED`、`pin_provenance=NOT_VERIFIED` 和 `physical_tokens=null`；运行、重试、发布和正式验收均不获授权。当前限于本地可信 staging，不抗恶意同账户竞争，不证明外部唯一性、来源、独立观察／保管、物理吞吐或费用资格。

[修订版 50250762160 attempt 1](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50250762160/attempts/1) 五项终态 SUCCESS。
- [Windows 普通用户实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50250762160/job/154987314134) 与 [Linux 非 root 实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50250762160/job/154985285051) 各自产生合成证据。真实已有 W05 单路零额度 `SyntheticRoute.evaluate` 只调用未修改的 EchoFixture 一次；见证包装调用原方法并核对实际返回、批准／能力／请求绑定和零花费。正例与另一个同正文不同随机标签的故意对照是两个独立本地生产进程，各一次调用而非回放／回退；每个均退出后才启动新的安装版 CLI。两边各 16 个拒绝对照，含重新 pin 的同文不同标签错配、重复观察、字节／摘要／范围／路径等，观察范围内文件未漂移。编排器保留预期标签并组合 pins，这不是第二个独立机构或真实外部观察者。
- [Windows 源回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50250762160/job/154985284880) 727 通过；[Linux 源回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50250762160/job/154985284976) 574 通过、153 平台跳过。旧实际 Windows Firefox 检查通过，包括 `INSTALLED_PINNED_RESULT_KEEP_PASS_064`。[历史 Linux 交接件回读](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50250762160/job/154994992920) 仍仅运输同次旧 035 的 1799 B；本轮 065 没有跨 runner 传输文件或原始日志。
- [首跑 50248140650](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50248140650) 产品 `68be7a2085411ca5e1847837a53e4f0fd5ec2f2a`：双平台新见证与源回归通过，独立的旧 Firefox 检查先于浏览器启动停在 `WORKSPACE_SETUP_FIXTURE_ROOT`，依赖回读跳过。继承脚本仍绑定 0.56.0，而本次候选为 0.57.0；修订只有该一处精确标签，目录、隔离、来源提交和摘要门槛原样。旧失败作为失败保留，没有降低门槛或归因用户原机。

效率证据：按原始日志首尾同一口径，062／064／065 成功 Windows 安装作业约 1172／1008／975 秒，Linux 安装约 238／239／257 秒。065 Windows 普通用户安装整个阶段约 8 分 37 秒，随后实际 Firefox 阶段约 6 分 46 秒，旧 Linux 回读还依赖这一步。它们说明 Windows 是关键路径，且一处标签漏改在昂贵阶段之后令整条路径再跑一次；不支持断言成功 Windows 跑次时长正在单调增长，也不能把全部耗时归给 065 新功能。适合记录的可检验方向是先验证重复分支／版本／入口配置是否能在同样候选身份和真值边界下更早发现漏配；不据此删减、模拟或豁免现有验收。

保持 041、053 原局部 HOLD：041 仍缺独立审阅的两臂、受锁定原件及隔离应用／恢复；053 仍缺合格非零合成候选、合法本地 fallback/defer 及 W04 现行尝试和账本绑定。没有真实模型、外部网络派发、真实用户／受保护数据、跨项目权限、额外费用、Owner 原机、发布、W07/V1 正式验收或阶段七授权改变。
