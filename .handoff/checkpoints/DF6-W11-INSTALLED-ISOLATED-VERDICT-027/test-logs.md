# 027 验证日志

[49963993483](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49963993483) 一次固定候选四项通过，`6dbb494c2019ccf752206db4f9fe1513f22ff6f8`，0.23.0 包 684074 B/71 项，双平台 SHA-256 `2d85c23d09b9e7be74c676045e7bce2f5fce7ae0823812510149c07651faefb8`。

- [Windows 源码回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49963993483/job/154005825142) 567/567；[Linux 源码回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49963993483/job/154005825428) 421 过、146 平台跳。旧版缺口据固定源码判定，不曾在旧版真实执行或否定历史结果。
- [Windows 普通实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49963993483/job/154006299723) 源未改变、隔离副本真实原判 [2,2] 一过一败、候选 [2,3] 全过；原 017 建议和双批准回归依然成立。真实受限 worker 后注入的是固定合成回执的矛盾数据，分别在 1/2 次调用后按原授权的隔离补偿停 HOLD，未交付。
- 同次安装中对 10 种异常 VERIFIED，status、终态 recover 和同事务 execute 重入均只读 HOLD，不重跑，不重写现场。文件快照不变，另行同进程直接守卫证实指定调用为 0，非系统范围的进程/FILE 遥测。已合法 RESTORED 或补偿过的 HOLD 的现有语义不改。
- [Linux 非 root 实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49963993483/job/154005825808) 同包，真实可移植策略正常 1/2→2/2 与 10 类拒绝；Windows 事务 explicitly not_run。未使用真实项目、模型、原机或发布。
