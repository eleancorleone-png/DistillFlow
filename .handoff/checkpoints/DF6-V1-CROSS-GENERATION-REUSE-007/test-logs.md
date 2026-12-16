# 007 工程结果与真实失败

初版 [run 49929022087](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49929022087) 两平台 W09 因旧 Rendering API 实际不存在的 `.data` 失败，Linux 安装框架 W09 子步骤也失败，Windows 包验证跳过。独立源码审查还发现相同 claim 的竞争者可能把幂等回执当成领取成功。后续改用 `.payload`、现有 CAS 下唯一竞争标记，另加可重复的两权威交错负例。未把首轮红灯当通过。

最终固定提交 `b044e5249de51735e91ae77b931add7cafefcfdc`，同包 0.6.0。

- [linux-package](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49929411140/job/153888695543): Linux 非 root 安装后，RT、W08、W09、W11 均通过
- [regression (windows-2022)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49929411140/job/153888696248): 475/475
- [regression (ubuntu-24.04)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49929411140/job/153888696318): 331 通过，144 跳过
- [windows-package](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49929411140/job/153888887371): 真实 Windows 普通用户安装后 RT/W08/W09/W11 均通过并清理

最终 W09 一次 Echo 求值，两次同权威 State 连接、读取重放不写；W11 同次匹配、串次、错针和封存不变；W08 保留真实跨进程的当前合成权威及旧包拒绝。证据的机器输出见 JSON。没有真实测定网络遥测或物理用量。
