# 011：不需要 checkout 的 V1 离线候选套件

固定套件工具 [`284fd7c1d85a246a0bf6af48ddc1836d3e58f67f`](https://github.com/eleancorleone-png/DistillFlow/commit/284fd7c1d85a246a0bf6af48ddc1836d3e58f67f)，内层产品仍是 010 原 `56064c07f3c3b056b1347db2f7d0988b3a58d03f`，SHA-256 `2794a01d437876d3692b626798f89b346b2ff1b91caa46e0793839e3d608c3f9`；外层可重建 ZIP 摘要 `50b6c1a381ab4005bda19c5424aa2bf62ed1160dcfe1b9746b48967372ad7f57`，597757 B。只含精确的四个约定成员，包含早期原安装器逐字节复用，未为这轮另写安装器。外层 pin 必须从可信套件之外的记录取得；内部清单不能当信任根。没有发布成品下载或签名。

[两项适用 GitHub Actions](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49933313050)通过：Linux 两次独立构建外层字节一致，Windows 从同固定产品重建得到相同外层摘要。普通 Windows 账号和非 root Linux 在无 checkout、无 Git PATH 的独立消费环境中先用系统 SHA 工具核对，再解包，用原安装器验证和安装，实际运行 doctor。合法但外部 pin 错的 ZIP、以及改过字节的 ZIP 均在触碰归档前拒绝，不运行套件携带的安装器，也不建工作区。Windows 外层已有受信的普通用户 token 验证 Python 工作进程；不声称连这个测试驱动也没有运行。原版同版本安装未被覆盖。

4 项套件单测属本轮；固定内层旧产品 486 Windows、342 Linux + 144 跳过来自 [010 固定回归](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49932313800)，这次没有重跑成新的 486。原机零介入、无新增付费、无真实模型或真实数据、无正式验收。

[机器回执](integration-receipt.json) · [固定用例](test-logs.md) · [冷复审](independent-review.md)

[013-P2 下轮精确缺陷修复](next-execution-prompt.md)。
