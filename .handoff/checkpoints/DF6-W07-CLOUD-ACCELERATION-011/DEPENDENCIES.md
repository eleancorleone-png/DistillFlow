# R11 依赖与执行许可

承接 [R10 固定依赖及许可](../DF6-W07-CLOUD-ACCELERATION-010/DEPENDENCIES.md)：x64 Python 3.10+、Node 18+、PowerShell 7.3+、Git、固定 SQLite 3.50.4、x64 MSVC 和 Windows SDK；Linux 回归用 GCC/OpenSSL、PowerShell 7.6.8（同历史固定摘要）。本轮无新增运行时第三方程序集。

- Windows 自带 SCM、LocalService 和 ACL：[服务入口](https://learn.microsoft.com/en-us/windows/win32/services/service-entry-point)、[控制回调](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/nc-winsvc-lphandler_function_ex)、[删除服务](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/nf-winsvc-deleteservice)。复用 OS 管理机制，未把 WinSW 或 SDK 二进制分发。评估过 [MIT WinSW](https://github.com/winsw/winsw/blob/v3/README.md)，但这种可运行任意程序的包装器扩大本轮入口，选择固定 Windows API/有限受控工作，不引入 .NET/额外包装器。
- Q02 公开文件：Microsoft PerfView 提交 `60db56b23ebf8995fcd202012c5ff070f1fb52ef`，[项目 MIT LICENSE](https://github.com/microsoft/perfview/blob/60db56b23ebf8995fcd202012c5ff070f1fb52ef/LICENSE.TXT)。定点 ZIP 1016 字节、SHA256 `7e1f6e04e23ba0fefa555cffa4142777b9f8c160c3ccd62cd8287b99c87838b7`；解包 ETL 16384 字节、SHA256 `66df3cefc602cf91718faecb290a6dd38e7a6e494fac37f4a9176f8e581af50b`。只读、只输出结构统计，不分发原样本。
- CI 源码包上传使用 [actions/upload-artifact 固定提交](https://github.com/actions/upload-artifact/commit/ea165f8d65b6e75b540449e92b4886f43607fa02)，标准免费公开托管执行，设置 14 天留存。包可以离线独立重建。
