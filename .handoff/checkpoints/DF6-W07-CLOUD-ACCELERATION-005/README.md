# W07 R5 · Windows 集成验证与原机接续

[最终托管 Windows 运行](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49402044180) · [机器可读实测回执](./windows-integration-receipt.json) · [工作流](https://github.com/eleancorleone-png/DistillFlow/blob/d56fadc41d1d2405f03d1402d1a17d45165233b6/.github/workflows/w07-r4-windows-replay.yml) 。

短读、回调 worker、CNG 和原件/回执链均为隔离合成验证；原机正式验收关闭 0 项。

使用[既有统一复现入口](../DF6-W07-CLOUD-ACCELERATION-002/offline-replay/README.md)和同目录 `sources.json`，不要重新生成清单或覆盖原工作区。两个源代码目录的 HEAD 需分别匹配清单的 DEV 和 FILE；将 `offline-replay` 放在同一个父目录，从其中运行：

```powershell
python -B -I -S .\replay.py
```

依赖沿用 Git、x64 CPython（SQLite）、x64 PowerShell 与 Node。此入口运行临时普通文件、进程和数据库夹具，不读真实原件或真实槽。失败时记录首次脱敏 JSON、退出码和失败阶段；不自动重放真尝试。其余原机工作只在专项授权及证据输入确定后推进：

- Q01：实际产品 VFS/后端、仍持有的 DB 原件与独立终态；Q1WTEST1 仅用于历史诊断封套。
- Q02：真实授权的 ETL 来源、实际原生事件相关、资源约束和同代次独立回读；普通文件短读不代 ETL。
- FILE：真实 writer STOP、角色与保管、原件和独立回读、正向 LogBuffersLost；未接既有生产槽。
- RT：实际监听控制器、独立观察、自然 drain 和正向 RealTimeBuffersLost；线程结束成功只能开放本地快照投影。
- Q04：受保护注册、真实身份与权威历史处置；比较现存回执摘要可保留 HOLD/UNKNOWN，不能授予重试。
