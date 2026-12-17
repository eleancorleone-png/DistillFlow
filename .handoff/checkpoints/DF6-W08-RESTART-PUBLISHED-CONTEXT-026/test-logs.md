# 026 固定运行与限制

- [最终 Actions](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49961657485) 四项通过；固定产品 `191d9a3f47721467d6ffd4937dc491d38811ce7f`，0.22.0，681356 B / 71 个文件，包 SHA-256 `cbab78a3d90476b5c78969259bb249f0b62cd78f2d297233ffcaac451c224fa8`。Windows 回归 [153998147641](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49961657485/job/153998147641) 563/563，Linux 回归 [153998147105](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49961657485/job/153998147105) 419 通过、144 平台跳过。
- Windows 实装 [153998561334](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49961657485/job/153998561334) 普通账户、非管理员、提权 0，临时账户 SID 匹配，清理空；Linux 实装 [153998147656](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49961657485/job/153998147656) 非 root。各用 17 个子进程场景，新 PID 实出包，继承 006 和 025 已装见证仍过。
- 同归档 ACTIVE 和 REVOKED/已留存 UNKNOWN 前后分别实际启动新接收进程，归档摘要不变，旧 ACTIVE 副本不能盖过当前权威。有效新读经指定 W02 备份、实际 2 次受限预览和 1 次消费，仅 [0,23) 进入数据字段，原任务/IR 与固定 W06 相同；任务仍未发送。另测过去输出和旧票不作权限，错误备份、缺当下读/任务权、过期或内容替换不交付。
- [首版 49961418489](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49961418489) 也是四绿，但独立冷评明确识别原结构组装与所谓独立编码同源，不能拒绝所有类型的结构替换。最终增加原任务、W06、实际数据、绑定来源与授权回执的独立逐字段核对，再复核当前权威/TTL。新版本七个组装替换注入按定向测试执行；首版未跑这些新反例，不称旧版红绿实跑。
- 控制端在子进程结束前不并发修改 keeper。上述结果不证明跨进程并发写安全、真实独立来源、整个权威回滚检测或原机行为。
