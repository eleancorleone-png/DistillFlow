# 077 固定云端证据

[运行 50389254346](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50389254346)尝试 1。固定产品 `754c0c894b786b2033831ed3f84a18ea78558bee`，0.67.0，87 文件／1,040,257 B／SHA-256 `41eb2b2fed05df26adbbbdc6e3e6aa1b41f5c56bf7b18ed93332601b6cc173e0`。四个预期作业成功，旧 relay 和非相关 Windows browser 场景未运行。

- [linux-package](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50389254346/job/155462467500) SUCCESS
- [regression (windows-2022)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50389254346/job/155462467947) SUCCESS
- [regression (ubuntu-24.04)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50389254346/job/155462468008) SUCCESS
- [windows-package](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50389254346/job/155463159247) SUCCESS
- [linux-result-read](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50389254346/job/155466363606) SKIPPED

Windows 源码 730/730；Linux 577 跑过、153 平台跳过。Windows 普通用户与 Linux 非 root 实装分别跑两次正向生产、两次脱离旧库的只读接收。真实同文的第二份字节钉配第一份 claim 拒绝；错误钉、错误内容重钉、重复键/CRLF/缺换行/多行等拒绝。取消及无效确认无结果。控制注入回调用后不确定、撤销、终端 stdout 丢失，每例一个真实 Echo、一个留存结果、无重放；这三例属受控注入，不是系统级观测。只在约定范围核对 scratch 和已装路径/字节无变更。没有 077 产物跨作业传输。
