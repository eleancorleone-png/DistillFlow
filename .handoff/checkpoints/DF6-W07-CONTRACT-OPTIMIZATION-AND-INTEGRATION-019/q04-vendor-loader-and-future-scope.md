# Q04：原机依赖装载验证与未来资格边界

本轮没有重新下载固定依赖，也没有重做 R18 执行端构建。沿用完整官方固定 ZIP 的摘要及 x64/v143 成员 pins，在原机短隔离目录只装载固定 `libsodium.dll`。读取锁定的普通 NTFS 文件、实际 bytes 与 FileId，核对实际映射位置以及两个导出地址，核查当前进程直接 IAT 目标。仅实际调用 `sodium_init`（返回 0）；`crypto_sign_verify_detached` 只核地址，未调用。随后卸载并删除本次临时 DLL。

原机进程直达 IAT 使用 System32 的相应模块以及已在当前诊断解释器目录的 vcruntime140.dll。该 CRT 的摘要是运行后核对，不是同时保留查验的权威来源；IAT 是装载后的直接目标结果，**不能证明传递依赖全集、预加载完整防护或真实发布闭包**。本次未启动控制端、执行器、观察端或 NC05，无角色资格或正式验收变化。

未获得任何新合法的同谱系历史材料，路径 A 未启动，旧案保持 UNKNOWN/HOLD。B 的最小真实证明仍需将所有旧能力、队列、代理、恢复和目标业务效应面对照成独立完整边界；每个提交效应点必须在同一次提交内核验不可回退的围栏；不能先检查再作用，也不能把 Job 对象或 `CancelIoEx` 调用推断为已没有外部副作用。用相同切面的独立复审证明两个作用域不交叉且旧权利不可复活后，才可向 Owner 提交最小的**未来 Q04 Personal 资格**附款 C。目前没有该证据，不提交正式启用、不指派自创保护授权、不重试旧案。原有 NC05、正式三角色发布与验收均不变。

[Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) · [CancelIoEx](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelioex) · [R18 发布证据](https://github.com/eleancorleone-png/DistillFlow/blob/f74c584bed15b6259b030a6570d183619418c433/.handoff/checkpoints/DF6-W07-REAL-INTEGRATION-ACCELERATION-018/q04-history-and-release.md)
