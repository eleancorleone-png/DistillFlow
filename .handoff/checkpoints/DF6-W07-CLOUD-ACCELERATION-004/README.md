# W07 R4 · 托管 Windows 合成实测

- [首轮：第三轮固定源码的原生 Win64 执行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49399188846)
- [终轮：第四轮固定源码及三个 Win32 专项探针](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49399767673)
- [可复用工作流（独立测试分支）](https://github.com/eleancorleone-png/DistillFlow/blob/61961e7dd02184d4bf3c9f74485184b849177efa/.github/workflows/w07-r4-windows-replay.yml)
- [结构化实测及独立复审回执](./windows-hosted-receipt.json)

两次实际运行均在标准 GitHub 托管 Windows x64 上成功。公开仓库的这种标准 runner 按 [GitHub 官方说明](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job) 免费；未用大型或付费 runner，也未上传付费存储制品。托管机的管理员/UAC 范围不能当作原机普通账户或者独立观察角色。没有运行真实 ETW、接入真实数据或修改实际槽。

## 接入原机时的最小动作

使用[既有统一复现入口](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/README.md)，只在另建的普通测试目录中使用本次 sources.json 锁定的两份源码（DEV `37e30937915c738b448510ffaaccee402859d934`，FILE `880e7ad66e650f5e247d7d83c8589c723e4959b6`）。把离线重放目录与两个干净 Git 工作树放在同一个父目录，按旧入口的既有依赖运行 `python -B -I -S .\replay.py`；不用改权限、ACL、执行策略或真实槽。如果原机验证失败，只归档首次脱敏日志和阶段，不自动重放真实尝试。Q02 的本轮云执行包装器专门限制为 GitHub 托管 Windows；不把它当作原机采集入口。RT 的单独 C++ 复现入口保留在 DEV 的 RT 源码目录。
