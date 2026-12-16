# 010 已安装诊断：不提供任务也可检查包内一致性

固定候选 [`56064c07f3c3b056b1347db2f7d0988b3a58d03f`](https://github.com/eleancorleone-png/DistillFlow/commit/56064c07f3c3b056b1347db2f7d0988b3a58d03f)，包 0.9.0，同一 SHA-256 `2794a01d437876d3692b626798f89b346b2ff1b91caa46e0793839e3d608c3f9`。安装后的 `doctor` 走既有 `verify_source()`，在实际运行模块导入前退出。无需项目、任务、用户路径、配置、网络或提供者；Windows 子进程只带系统 bootstrap 需要的 SYSTEMROOT，Linux 空环境。

[四项云端作业](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49932313800)均成功，Windows 486/486，Linux 342 通过、144 平台跳过；两台均实际安装。Windows 真实普通令牌、Linux 非 root 均验证已装包正常返回 0，改动一个必需非 launcher 模块后返回脱敏 HOLD 与重新使用独立校验的原包的提示；恢复后再过。测试见证不加载运行模块、不读取仿真配置/项目，未观测外部网络流量，未对用户状态写入。

首轮 [49932078266](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49932078266) 在真正测试前因浅克隆深度 16 已无法找到旧基线失败；改为固定候选的真实祖先校验，仍保留原锚点和门禁。再收紧 doctor 子环境。只证明内部源记录一致性，不验证安装器或 launcher 本身的签名/权威、不证明状态就绪或 V1 完整、不做正式资格或原机验收。

[机器回执](integration-receipt.json) · [固定测试](test-logs.md) · [冷复审](independent-review.md) · [下轮](next-execution-prompt.md)
