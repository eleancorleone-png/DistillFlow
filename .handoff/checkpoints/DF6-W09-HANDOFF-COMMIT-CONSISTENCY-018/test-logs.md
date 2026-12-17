# DF6-W09-HANDOFF-COMMIT-CONSISTENCY-018 · 双平台红绿证据

最终 [run 49942230076](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49942230076) attempt 1 四项通过，同包 `0acc774b09cd91b844831d462e654c6291c39eb47e70de82170bd5f019ce2ec4`，产品 `31ac838cacb3a1d3cde8ea256638b0f2bfaa145a`。

- [Windows 普通用户实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49942230076/job/153933104180) 和 [Linux 非 root 实装](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49942230076/job/153932930974) 都在当前安装包中仅将固定 017 的 State 读方法替换为旧方法。缺本人 result command 时旧 W09/W12 误报完成，新状态和重入拒绝并且工作区 UNAVAILABLE。Windows 临时普通 SID 匹配、无提升、清理无误。
- 五种拒绝：双向孤项、即使拥有对应请求摘要的相等/倒序 revision、坏请求摘要。拒绝后不读取绑定源；合法无关提交间隔可继续，012 全量审计仍报告无关破损，015 仍真实检验字段和意义。快照与软件守卫观察未见 W05 调用和持久变化，不代表系统级追踪。
- [Windows 521 通过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49942230076/job/153932930980)；[Linux 377 通过＋144 平台跳过](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49942230076/job/153932930495)。首版 [49941908893](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49941908893) 四项绿但被冷审收紧。中间 [49942106217](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49942106217) / [49942152273](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49942152273) 两平台回归绿、Linux 安装 W12 检查退出 1、Windows 包未运行。源码显示探针新增 SQL 的固定引号计数没有同步，日志未显示具体断言；终版更新严格白名单而非放宽。另补全 SQLite 字节类型、异常脱敏及独立验证顺序。
