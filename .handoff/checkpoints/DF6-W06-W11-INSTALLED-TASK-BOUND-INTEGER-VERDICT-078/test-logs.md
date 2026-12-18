# 078 固定云端证据

[运行 50391168898，尝试 1](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50391168898)，0.68.0，87 文件／1,045,436 B／SHA-256 `709835b604ea6a2c6eb5c62119d0b5e5369aed751f86678dcb79bb0fd48622d3`。四个预期作业成功，旧跨作业中继跳过，未跑无关 Firefox 场景。

- [regression (windows-2022)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50391168898/job/155469235676) SUCCESS
- [regression (ubuntu-24.04)](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50391168898/job/155469236311) SUCCESS
- [linux-package](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50391168898/job/155469236356) SUCCESS
- [windows-package](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50391168898/job/155469903805) SUCCESS
- [linux-result-read](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50391168898/job/155472696167) SKIPPED

Windows 730 源码用例通过；Linux 577 通过、153 平台跳过。Windows 普通用户、Linux 非 root 安装各得到真实 2 个有序求值结果，匹配退出 0、不匹配退出 3，双方两个结果摘要完全一致（`5e14b554a9ece43d1844b23a8223e8f53825f74daf186cd05736728df79eba93`、`80453b3fd6e086be20d4af209e2358e5805afd6f3f82d194e73a3754f58cddbf`）。8 种受控情形无 W11 材料路径处理/读件/求值：三种绑定预览、保留旧绑定后改约束、合法改钉策略、错误任务钉、错误绑定、任务歧义；另观察同字节对象替换被拒绝、原件及旁邻/调用目录在观察范围不变。未声称 OS 广域断言或真实任务语义资格。
