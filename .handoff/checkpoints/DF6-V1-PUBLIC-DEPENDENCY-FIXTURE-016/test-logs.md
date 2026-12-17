# DF6-V1-PUBLIC-DEPENDENCY-FIXTURE-016 · 固定安装与测试证据

最终 [run 49938948379](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49938948379) attempt 1 四项通过。产品 `e25cd877f626cf536ceffe1623cd3215098e01c9`，包同 SHA-256 `f3d7db5ef0e4054cbba6d1813ce89a3f94ea1db5c870961694713dfffe22c74c`。

- [Windows 普通用户实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49938948379/job/153921855448)：临时用户 SID 匹配，非管理员、elevation 0，两个真实固定 FILE 回执绑定原始字节；新旧两固定变体独立计算批准均成功，4/5 的观测原 [2,2]、候选 [2,3]，保留明确 1/2→2/2。事务内只含原隔离机制的四文件、无依赖源，主文件与依赖原件不变，新进程回读相同。同一已验证交易不会重新运行测试；注入首个 worker 未知只得到 HOLD，不能重放。
- 32 个固定负例含批准混用，旧/新 manifest、preview、两方向 status/recover intent pin，恶劣输入、工作区硬链接、junction 和错字节按实际拒绝。零未授权下游动作限定在观察/测试的守卫与副作用核对，部分 FILE 启动后的拒绝允许保留已有审计，未声称所有拒绝零写入或逐子进程系统级遥测。
- [Windows 510](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49938948379/job/153921627904)；[Linux 366 实过 + 144 跳过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49938948379/job/153921627852)；[Linux 非 root 同包安装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49938948379/job/153921627449)；Linux 不宣称运行 Windows native FILE/隔离试验。
- [第一个候选 run 49938644160](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49938644160) 已绿；冷审定位操作文档旧变量和数组不能刷新，终版随包修正并增加另一方向错误 intent 不能恢复的覆盖（31→32），未改产品事务引擎。
