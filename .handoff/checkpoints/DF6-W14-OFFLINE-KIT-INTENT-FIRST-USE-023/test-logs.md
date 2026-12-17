# 023 固定验证日志索引

- 工具提交 `ca769f04f387e28c3c07ad95e70fe0620fb5ea86`；内包产品提交 `3d8e1dba9a6acf8223941464a2e76a8d7e664898`；[Actions 49952177025](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49952177025)，第 1 次，两项成功。本轮没有失败运行；上一轮失败和平台跳过没有改写。
- [Linux 153966528190](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49952177025/job/153966528190)：4/4 定向回归。两次构建逐字节一致，外包 664857 B，SHA-256 `6719284d120ac9bd727a033b669c1f9130f00f9b16e63c07facbe84312467709`。内包 638625 B / 68 载荷不变。系统 SHA-256 校验早于解包；错外钉、改包、错内包或安装器钉先拒绝；同版不覆盖。非 root 安装，doctor `INSTALLED_SOURCE_CONSISTENT`。`windows_native_intent_first_use=SKIPPED_LINUX`。
- [Windows 153966654508](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49952177025/job/153966654508)：同源另建，同外钉；先验外钉再打开，随包 Python 前核两项内钉。同版拒覆。临时普通身份 SID 匹配，Users 正、管理员 SID 负、提权 0；无清理失败。
- Windows 同次安装实际 FILE 交付 `ba8f2793bc8861b93e73a71337572baaf2503bf47b8a932beef73f95b13c2571`；A 请求 `26a3b84d9935287cfc922578b254b1b68e818b068f74d12f21ebce9c0806102a`、预览 `902cfd419a36991c0fa52732f7c380cdcf16e259b8f1b4fc55c3082ce0e62f27`；只改 task 的 B 同 A 原两钉得到退出 2、脱敏 HOLD、无新预览，A 与源、规格、状态未变。另用同装同参的窄守卫核 FILE 等晚操作为 0，不是系统遥测。意图按字节独立重算，目录摘要调用现有安装模块重算。
- 执行的是指南同参数、同样例、同预期的自动见证；未逐行粘贴运行文档。Runner 可以有检出，消费者无需检出或 Git 路径；Linux 跳过 Windows 特性。022 的通用包回归仅固定引用，不算 023 重跑。无原机、模型、发布或正式验收。
