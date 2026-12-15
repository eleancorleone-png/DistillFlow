# R44 · Q01 角色边界与 Q02 依赖优先读取

**Q01 仍为 HOLD，未采纳契约；W07 正式验收新增 0。** [固定产品](https://github.com/eleancorleone-png/DistillFlow/tree/d82b719738146d39f0bb1ec3c1ad5139f64a5695) · [统一治理入口](../../AGENTS.md) · [工程回执](integration-receipt.json)。

Q01 在可信单用户产品的“独立”指真正的控制权：候选拿不到签发密钥，不能改变撤销或重登记/改写观察原件；观察者不能替授权者放行。允许同一可信 Owner 管理受保护的实际 Windows 上下文或利用独立服务，不要求不同自然人、不同主机、TPM 或抵御该 Owner 恶意及信任域共同回滚。“同一 Windows 账号的文件夹/进程/两把钥匙”不够。现行契约和 013-P1 物理账本适用范围未变，JIT 授权、同次观察和只读恢复仍是有效业务要求。

确认本机限制无需绕过：令牌中完整性且未提升、无管理员组；SCM CONNECT 成功，CREATE_SERVICE 权限返回 5；现有项目运行身份停用，已知项目服务名返回 1060。[微软 SCM 权限说明](https://learn.microsoft.com/en-us/windows/win32/services/service-security-and-access-rights)。这里没有任何创建、启用账户或改 ACL；也没有推定所有合法隔离方式都不可用。R22 无新增服务路径需要真实预置角色；R30/R41 对象固定、R31 完整读回及 R43 POST 前门已可复用。下一次只在合法角色和保管入口就绪后做真实权限负例及同次实证，核验后提交 P1–P6 版本和 013-P1 适用范围裁决。旧 Q01-L01–L05 不追认。

## 转向 Q02（D/F）与本轮交付

固定 R43 的 `CrossTurn.prepare(strategy="selected")` 会先取回每个获准正文，再计算静态闭包。R44 新增显式的、同一可信进程内的先登记后依赖优先读法 `enroll_dependencies` / `prepare_indexed`。复用既有 R35 规划器、R31 完整取回和 R39 授权/发送边界；先检查原获准目录权限，核对计划来源和实际对象；同摘要伪造、撤权、版本不符在读正文前拒绝。动态/不足时只退回仍获准范围。原默认路径、活工作树和现行验收范围不被替换。

| 原机公开合成样本 | 实际 FILE 保管正文取回 |
|---|---:|
| 一次登记，单独付出 | 3 次 / 97 B |
| 原先选依赖的新 FILE 会话 | 3 次 / 97 B |
| 已登记后的依赖优先新 FILE 会话 | 2 次 / 66 B |

实际请求 SHA 相同，369 B。无模型调用及费用；这里不是物理 I/O、耗时或整体成本较低的证明。虽然 FILE 会话是新开的，索引仍在同一可信进程，不支持重启后恢复或导入不受信图；首次登记加一轮不声称总成本下降。

Windows **331/331、311 个唯一 ID**，R43 328 次无遗漏；独立原机定向 3/3。自评及冷评 **87.5/100，CONTINUE**，与 R43 持平，低于 R42 的真实模型同次实证轮。保持实际权限结论与工程成果分开；不启动 W08/E03。

## Owner 补充：初代普通 Runner 资产已核实继承

先前已在原机实际建成普通账户、验证隔离 ACL，并完成**一次真实普通用户运行**。准备回执只证明准备；随后独立的运行回执才证明精确 W07Runner SID、主令牌、中完整性、非提升、无模拟/管理员 SID/敏感特权及普通合成 BR004 通过。原件：[`provision.json`](https://github.com/eleancorleone-png/DistillFlow/blob/c3bde7e56244ac705e833169186b2d200252f00f/.handoff/checkpoints/DF6-W07-RUNNER-PROVISION-001/provision.json) · [`engineering-receipt.json`](https://github.com/eleancorleone-png/DistillFlow/blob/c3bde7e56244ac705e833169186b2d200252f00f/.handoff/checkpoints/DF6-W07-RUNNER-PREFLIGHT-001/engineering-receipt.json) · [`ordinary-native-run-receipt.json`](https://github.com/eleancorleone-png/DistillFlow/blob/c3bde7e56244ac705e833169186b2d200252f00f/.handoff/checkpoints/DF6-W07-Q03-FILE-TOKEN-GATE-R2/ordinary-native-run-receipt.json) · [`token-query-results.json`](https://github.com/eleancorleone-png/DistillFlow/blob/c3bde7e56244ac705e833169186b2d200252f00f/.handoff/checkpoints/DF6-W07-Q03-FILE-TOKEN-GATE-R2/token-query-results.json) · [`engineering-receipt.json`](https://github.com/eleancorleone-png/DistillFlow/blob/c3bde7e56244ac705e833169186b2d200252f00f/.handoff/checkpoints/DF6-W07-Q03-FILE-COMMISSION-PREP-R1/engineering-receipt.json)。

直接继承固定仓库中的准备脚本、另凭据启动器及子进程令牌核验；保留固定 4 字节查询曾修复旧探测的经验，不能把管理员诊断读成普通 Runner 实跑。**不重新建账户或重做令牌组件，不复用旧凭据重置授权。** 当前同名测试账户停用，与历史可用的普通启动上下文不同；不能从当前状态反推历史未运行或推测停用原因。历史原件明确未证明真实签发、撤销及独立保管；观察/作业控制权仍需一次合法实证。Q01 HOLD，不扩大验收。
