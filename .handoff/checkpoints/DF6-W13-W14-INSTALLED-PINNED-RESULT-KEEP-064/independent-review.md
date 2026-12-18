# 064 条款 A 独立终评

结论：PASS（限真实安装的固定 043 非源码执行样例，终态后主动本地留存及只读核对）／CONTINUE。八维沿用现行次序：9/10/8/9/8/9/9/7。以 063 的 9/10/8/9/8/9/9/8 为对照，仅末维降 1 分、均分降 0.125，无任一维降两分或尚未闭合的本轮材料阻塞，条款 B 不触发。连续三次见证接线返工是可核查的交付成本，不按单次成功抹除；后续在不降低验收门槛的前提下，考虑收敛重复的分支与入口配置。

固定独立 C：`54b82d22f5cdd26b75b4e13cee8f835c3aa5702b` 的 063 检查点接续提示词。候选 `7c4b5fa5ced23a6d710d826f7c1707e1b0342988`，以 `d03694eed8b746d8351b9554a3b48f34fea12984` 为产品基线；同一安装包 0.56.0、86 文件、996819 B，SHA-256 `505589a885aaffb0a074bed93860dcbdbf965fed5cb29b4026c6ad26d85cde50`。

软件增量：专用 `workspace --half --pinned-data` 固定 043 模式、真实显示已核对终态后，才新增明确的「本地留存这次结果」。不扩展 first-task；批准、审阅、停止、失败与不点击均不产生新交接件。操作在现有工作台锁、当前合成读写策略、ACL 版本、同任务和期限校验下执行，仅一次独立终态 nonce，无提交路径参数。保存只通过 `fixture-status` 重读有界隔离事务证据，与当前计划、进程内结果和 pin 精确比对，不打开原源码、原规格或原预览，不重跑测试。复用 035 私有目录单叶、同步刷盘、Windows 不覆盖发布、写后同一字节核对、稳定限长读；边界不明保留 UNKNOWN、不再提交，不更改原隔离判定。未确认不等于未写，不能承诺浏览器收到了应答。

只读范围：`task-result-review --file ABS --sha256 HEX` 才能核对新 `DF.PUBLIC.HALF.PINNED.RESULT/1`；严格锚定固定样例角色、原件和候选、冻结策略、精确字节和实际有序观测。035 原有语义和 044 浏览器接收范围不变，即使提供 pin，044 仍拒接 064。保存的证据不含源文本、文件路径、授权能力、nonce 或事务身份；结果来源始终 UNVERIFIED。pin 只能验证拿到的确切字节和内部固定一致性，不证明谁执行、跨设备合法来源、当前资格或授权。受控本地限长读与原子行为不等同于抵抗恶意同账户并发、断电持久性、生产级长期存储或 OS 全域遥测。

固定运行：[50235867829 attempt 1](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50235867829/attempts/1) 五项终态 SUCCESS。
- [Windows 普通用户真实 Firefox](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50235867829/job/154938216723) 的 `child_receipt.workspace.pinned_keep_064`：独立终态不点击对照无交接件；另一次真实流程先核对基线 1/2、候选 2/2，有序实测为 [2,2] → [2,3]，见证用户操作由固定 CI oracle 提供，不是 Owner 或外部授权。实际点击一次才得 2506 B 文件；退出生产者、原路径搬离后，实际安装产品的新进程只读，通过；过早、错 nonce、旧批准 nonce、重复、缺/错摘要、修改输入、旧 044 不扩展均有拒绝记录。
- [Linux 非 root 实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50235867829/job/154936609590) 原生调用已有纯数据求值器从同一公开样例独立生成，只读核对同样 2506 B，SHA-256 与 Windows 都是 `8cb9590e38b651c478f8e3da6fd70c9afa80baa9abac4c92cd77fdaec89e2e8a`。这不是传输 Windows 文件，也没有 Linux 写工作台能力。独立 [历史 Linux relay](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50235867829/job/154945515155) 仅验证同次 035 的 1799 B 老结果；064 文件未进入 relay。
- [Windows 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50235867829/job/154936609935) 721 项通过；[Linux 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50235867829/job/154936609828) 568 项通过、153 平台跳过。补充受控测试明确区分：占位文件与终态矛盾不发布；写后读回异常或发送异常时实际单次留存、未知、不露 pin、原 VERIFIED 不变、重复无效。此类注入不是生产断电或真实 Firefox 网络故障证据。

保留失败链：
1. `a8f408205150749e9f8bbafc915b9da20b2cbb56` [50233227505](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50233227505)：双端源回归在 058 精确分支检查失败，Linux 实装通过，Windows 见证在外层参数门槛报 `UNEXPECTED_KIT_FIXTURE_ARGUMENTS`；依赖 relay 跳过。
2. `a0c2ed48b31adc679ad2fd4a008cc0502ef375e9` [50233692123](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50233692123)：仅将 064 精确纳入 058 旧检查，公开同仓/非公开/异仓拒绝边界没变。双端到达 721 项套件，但发送异常探针的预配对测试夹具在启动输出访问 None，未抵达注入点；Linux 安装通过，旧 Windows 参数仍拦，relay 跳过。
3. `9ce651dab2ceaa4bd31b3a3a2f9927dfdd4536ef` [50235020811](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50235020811)：仅给该测试启动输出非秘密占位，真实终态 nonce 及注入断言不变；双端源回归和 Linux 实装通过，Windows 外层精确参数仍拦，relay 跳过。最终版仅在该见证外层接纳既有 PowerShell 已发送的 064 专用参数，不放开任意参数，产品权限和前三次产物都不被改写。

对应 FR-08/11/12/14 的狭窄、可用增量，而非整项资格或发布。无用户真实数据、真实模型、跨项目操作、源执行、原机、支付、W07/V1 或阶段七资格改动。041 仍缺独立审阅的两臂、受锁定原件及隔离应用／恢复；053 仍缺合格非零合成候选、合法本地 fallback/defer 及 W04 现行尝试/账本绑定，保持原局部 HOLD。
