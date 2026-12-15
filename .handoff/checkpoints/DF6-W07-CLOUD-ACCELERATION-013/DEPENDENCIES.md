# R13 固定依赖、许可及运行范围

继承 [R12 依赖与许可](../DF6-W07-CLOUD-ACCELERATION-012/DEPENDENCIES.md) 和 [R11 SCM 入口](../DF6-W07-CLOUD-ACCELERATION-011/README.md)。没有增加生产依赖或注册真实角色。

- [Windows SCM 控制处理程序](https://learn.microsoft.com/en-us/windows/win32/services/service-control-handler-function)、[服务状态](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/ns-winsvc-service_status)、[Job Object](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)：系统 API；R13 复用 R11/R12 SCM、具名状态、LocalService 与 Job 实现。Windows 二进制用 MSVC x64、C++17、动态 CRT；需原有 [VC++ Runtime](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files)、x64 CPython 与 Node.js。程序不打包第三方运行时、生产密钥、业务记录或真实原件。平台专属构建元数据以 Windows 作业为准。
- SQLite 3.50.4 [官方 amalgamation](https://sqlite.org/2025/sqlite-amalgamation-3500400.zip) 沿用现有公开域源码，ZIP SHA256 `1d3049dd0f830a025a53105fc79fd2ab9431aea99e137809d064d8ee8356b032`；运行器继续检查内部 SHA3。PowerShell 和 Node 使用原回放入口已匹配的版本；Linux PowerShell 7.6.8 Debian 13 包 SHA256 `cd05cabe61c23f6f7f82e8fe6ffceb8ce8da23edc762b6d95f6f80a3951b709f`。
- 两份公开 [PerfView MIT 夹具](https://github.com/microsoft/perfview/blob/60db56b23ebf8995fcd202012c5ff070f1fb52ef/LICENSE.TXT) 继承原公开摘要，只有 TraceLogging / CLR；不当成 Kernel-File 原件。额外 [dissect.etl 3.14](https://pypi.org/project/dissect.etl/3.14/)（AGPL-3.0-or-later）仅作隔离 Linux 独立读取对照，不链接、不重新分发、不进入打包或 CI；结果、固定 wheel 摘要和对照脚本见 `q02-contrast.json` 与 `q02-contrast.py`。合成数据派生副本的 CPU 字段用于第三方解析诊断，不复用签名，也不代替固定原向量。
- Windows 工作流沿用 R12 固定 checkout / upload-artifact / download-artifact 提交、contents:read、关闭 checkout 凭据持久化；仅公开仓库指定 GitHub 托管 Windows x64 push 首次尝试。受保护角色/原机/采集的专项权限不变。

本次托管应用侧 Python 3.12.10、Node v22.23.5；两者独立于 Actions 自己的 Node 运行时，GitHub 将固定 action 的旧 Node20 目标以其托管 Node24 执行。这个宿主警告不是候选运行失败，也不需要为此再次触发同版工作流。
