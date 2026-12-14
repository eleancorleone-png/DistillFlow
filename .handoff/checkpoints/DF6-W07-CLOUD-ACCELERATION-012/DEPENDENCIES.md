# R12 固定依赖及许可

继承 [R10 工具链与许可](../DF6-W07-CLOUD-ACCELERATION-010/DEPENDENCIES.md) 和 [R11 SCM/公开样本](../DF6-W07-CLOUD-ACCELERATION-011/DEPENDENCIES.md)。Windows 候选 PE 只打包本仓库编译的 service 与 RT frame；运行时由预装 x64 CPython、Node.js、Windows SDK 系统 API 和兼容 [Microsoft VC++ Runtime](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files) 提供。使用动态 CRT，不向包里复制微软运行时、解释器、Node、SDK、PowerShell、SQLite ZIP 或生产秘密。构建与独立安装分别登记实测 Python、Node 版本和二进制/ZIP 摘要；MSVC /Brepro 用于构建，独立作业复用同一个包，不声称跨任意 MSVC 版本字节等同。

Windows [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) 在子进程执行任何脚本前完成归组，清理异常时不按任意 PID 杀进程。LocalService 属内置测试主体，不新建身份。部署件传输复用 GitHub Actions 的 [upload](https://github.com/actions/upload-artifact/commit/ea165f8d65b6e75b540449e92b4886f43607fa02) 与 [download](https://github.com/actions/download-artifact/commit/d3f86a106a0bac45b974a628896c90dbdf5c8093) 固定官方提交。

Q02 新有界样本来自 [Microsoft PerfView MIT](https://github.com/microsoft/perfview/blob/60db56b23ebf8995fcd202012c5ff070f1fb52ef/LICENSE.TXT) 同一固定提交的 gcevents.etl.zip。发布 ZIP 2928 B，SHA256 `f6edadb2aebc6ed2fc7a2adae4e6fc3f322c89df7acde97c626a95d8ff4dc6a9`，解包 ETL 327680 B、SHA256 `5c10150fc9a321542135625b94dace3d4c33c1b47ea0a2f9e1a517927fd08f29`。只读解析，不分发原件、来源标识、路径或载荷值。旧 primitive-types 双摘要仍独立核对。
