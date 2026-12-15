# W07 R15：关键路径工程整改

继承 [R14 审计](../DF6-W07-FULL-ENGINEERING-ASSET-AUDIT-001/README.md) 与 R13 有效源码；没有重做审计、部署角色、增加冻结门、新开槽或执行真实采集。六条工作线的 [实际源码增量](engineering-delta.json)、[R14 缺口对照](remaining-engineering-gaps.json)、[原机接续](original-host-resume-plan.md) 分开记录。候选、部署、合格证据、正式验收不可混用。

| 线 | R15 实质增量 | 未闭合边界 |
|---|---|---|
| FILE | 正值使用独立类型化返回通道。合成普通对象中的 4294967295 经持有、E2 签名、独立回读、E1 对照进入借租校验，没有截断或符号转换。普通文件有跨进程读回，R1 终态来自隔离 fixture，不构成独立信任域。保留历史诊断 exit 22，独立变体的正值分流置于诊断退出前；原生写入器只做构建检查，没有执行。校验严格拒绝 NUL 别名、错批、错对象、错计数和不可信终态。 | 在候选层缩小 C-FILE-CARRIER，不代表实际保护端已接。隔离运行仍 HELD；需真实当前签发/撤销、保管、保护读回与同次原机正值证据。 |
| Q04 | 在同一连接的握手回复后接既有 guard、#17 摘要和使用时重查，保留进程与原截止时间做一次有界等待。隔离 SQLite 适配对已有 acquire/recheck 两个语义边界提供候选，18 个真实测试数据库分支涵盖成功匹配、失效、回退和确定/未知终态。 | Windows 尝试对有意缺少真实提供端的独立对象做负链接，不执行 NC05。ACK 不授予权限。实际角色受保护 cut、作用栅栏、其他真实提供方和无桩发布链未完成。C 线仅复核授权可见的公开历史，仍为 UNKNOWN/HOLD，不得重试或登记。 |
| Q02 | 持久化意图先于作用，在隔离路径预留 8,192 B 原始容器及 3×33 B 控制记录，8,290 B 限额在效果前拒绝；真实子进程故障注入、并发、跨调用合成来源时钟回拨均有回归。复用公开 v3 双记录核验及同代输出关联。 | 有界的是受控的四项合成输出，不涵盖文件系统元数据、真实 ETW、验证暂存、peer 等 I/O；监督仍存活只保证受限路径至多一次收尾，监督中断保留未知。原生硬上限、崩溃后真实 STOP、私有 P2 全索引和保护终态仍需工程/资格。 |
| Q01 | 父 VFS 显式区分 win32 与 win32-longpath，严格校验注册和路径不隐式退回；保留实际 DB 对象、代次及 BUSY 收尾。 | 历史 G16 只作为规范差异的依据。真实 q15/q16、VFS/guard 持有者、独立发包计量未核；没有发包。 |
| RT | 绑定真实布局的 QUERY / STOP 输入和输出副本、同代独立观察、原回调尾部与终态判定；拒绝原始额外模式、偏移漂移、别名观察关联和不自然 close 时序，保持两个允许的自然返回顺序。两个测试读端共用同一 Witness，不是正式独立观察主体。0x00400000 是混合关机时停跟踪位，数值来自 [Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/etw/logging-mode-constants)，与旧回读 0x400100 相符，但不能证明旧调用的身份或现场成因。 | 不把 0x400100 归一为 0x100。未启动 ETW，未取得真实自然 drain 和正 RealTimeBuffersLost。 |
| 共享 | 在现有 R1 parser 之上只读区分确切最后结清、HELD、旧 attempt 和不匹配的固定摘要；修复 PowerShell 等值忽略 NUL 的反例。没有开新槽，旧借租/持久互斥/守卫不变。 | 本地只读判断不授予 capture、续租或重跑，排他仍需原有持有者和当前授权，不能证明 ABA 不可能。 |

Q04 的等待语义仅使用已存在的同一保留进程引用与原截止，见 [Microsoft WaitForSingleObject](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject)。权威历史证据限制、核实范围和可触发新核查的条件见 [单独机器回执](q04-history-check.json)。

[统一回归原始记录](regression-results.json) · [源码和实际作业清单](integration-receipt.json) · [冷复审](independent-review.json) · [八维评估](self-assessment.md)


## 固定回放与证据

- 最终 DEV `b0463459e1d58c4a827aaae78fa08f6f7125cd1f`，树 `687b98b75a9fafa2c96dac8500c5699a62520dea`；FILE `0a609e5611d34e38864b020a61e65300d221607a`，树 `4acf99f84d1885dc89c8430ea5a0846754e6e12f`；Windows workflow `b842ac32f54bc9be97dadfeeb866a272311b2665`。
- [最终 Windows 作业](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49516278558/job/152443661378) **24/24 步骤成功**，28 个统一回归组与最终 Linux 逐项相同；组数不是去重用例数。Windows FILE 保留原始合成计数 4294967295、21 类列名拒绝及其他资格否决；Q02 有界合成新增 10 项；Q01 真实临时 DB UTF-8 路径 1089 B，仍仅隔离 VFS；RT 32 项通用和 17 项 Windows 桥验证；共享只读检查 10 项。
- Windows Q04 18 个隔离 SQLite 分支及 ACK 后限定等待通过，controller / executor 的无桩负链接分别检查此固定拓扑下的受保护未绑定依赖，observer 仅原生对象编译；三角色均未装载部署，未运行 NC05。此界限既不是“未实测”，也不是“已经正链接”。[首个 Windows 作业](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49515378461/job/152440549647) 保留 23/24：Q04 的 MSVC /TC 将 COFF 和 import lib 误作 C 输入，最终改作源文件编译、对象显式链接，未修改角色、权限、候选裁定或放宽边界。
- [固定源码包](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49516278558/artifacts/16865249464)（源材料，不是安装包；2026-12-29 10:16:23 UTC 到期），内部 ZIP SHA256 `2531d20a99fad35f0ac045177d1b1da124199a591a5943440b3e9ab1e6574a3d`；清单 213 项，SHA256 `b9be62eb7b6ae7608743124e5090ba87ac481f90d70bcef4dd7795eb0276f51c`。Linux 两次构建字节完全相同，Windows 同摘要。
- 到期后，以并排的固定 `dev/`、`file/` 与 [offline-replay](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/) 重建：`python -B -I -S ./offline-replay/candidate_pack_r15.py --export` 后 `--check`。普通回归是 `replay.py`，Linux 加 `--linux-fixtures`。Windows 原生检查依赖现有 x64 MSVC、Python、PowerShell、Node、SQLite 3.50.4 固定包；Q04 executor 负链另验证 libsodium 1.0.21 导入包，但不运行真实 DLL。未重复 R13 的长驻留/异机安装验证。

下一轮先处理 Q04 真实保护提供层/确切闭包与 Q02 原生作用前边界；同时准备 FILE 正向候选落到真实角色的最小接线。只在合法新出处出现时再次核 Q04 权威历史。不动原机、不追打未知尝试，冻结验收新增关闭 **0 项**。
