# 033 云端实装及回归

[Actions 49980284437](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49980284437) 四项首轮通过。候选 `4536d52b449f06d636c1a391604134dad1bce58a`、0.29.0、767442 B / 75 文件、Windows/Linux 同包 SHA-256 `e8bf7ade9b6a98dcea9018262e29c31146473d5959b7d25abbb8fdbc23e82aea`。

- [Windows 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49980284437/job/154059464828) 605/605；[Linux 回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49980284437/job/154059464347) 459 通过、146 平台跳过；双端 5 项新增测试方法通过。
- [Windows 普通用户](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49980284437/job/154059907981) 无管理员或提升、清理失败空；[Linux 非 root](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49980284437/job/154059464888) 同包。真实新进程管道双确认、取消、旧确认拒绝及已用目录拒绝。Windows Firefox 的 024/029/032 是旧回归；Linux 浏览器未运行。
- 两端各 11 场已装模块控制注入。纯丢确认在底层 submit 已返回后扔 OSError，首路/接替/Echo/result 各 1，唯一一次提交尝试；已核留存退出 2，状态、命令逻辑摘要、修订 6→6、写序 7→7 保持。旧 028 相同场为 UNKNOWN。相同异常在调用底层 submit **前**抛出则没有 result、修订 5→5、写序 6→6、仍 UNKNOWN；前置 Echo 仍已发生，不能自动重试。
- 普通及丢确认路径的晚撤权或到期、有记录但矛盾 ACK 均为 UNKNOWN；先前中断时 HOLD_NO_REPLAY。输出失败不重打，不能证明送达。不声称复现了生产 ACK 故障、物理零 I/O、跨进程权威或外部结算。
