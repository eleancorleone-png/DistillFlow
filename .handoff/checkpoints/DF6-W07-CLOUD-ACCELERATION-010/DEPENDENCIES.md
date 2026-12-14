# R10 隔离构建与运行依赖

本候选不安装这些依赖、不打包第三方二进制、不注册系统服务或信任。运行前需已有 x64 工具；缺失时退出，不发布候选树。复现报告保留实测版本、源码提交和摘要。列出的库或 OS API 不因此被授权用于原机真实数据。

| 依赖 | 版本和范围 | 来源及许可 |
|---|---|---|
| Python / Python 标准库 | x64 Python 3.10+；隔离进程、临时文件、SQLite 端使用 | [Python PSF 许可证](https://docs.python.org/3/license.html) |
| Node.js | 现有 Node 18+；Ed25519/CNG 测试不引入 npm 依赖；actual 版本见回执 | [Node.js 许可证与第三方通知](https://github.com/nodejs/node/blob/main/LICENSE) |
| PowerShell | 现有 PowerShell 7.3+；Linux 固定 7.6.8 Debian 13 amd64，SHA256 `cd05cabe61c23f6f7f82e8fe6ffceb8ce8da23edc762b6d95f6f80a3951b709f` | [PowerShell MIT 许可证](https://github.com/PowerShell/PowerShell/blob/master/LICENSE.txt) |
| Git | 固定源码对象和 LF 镜像；无运行中下载 | [Git GPLv2](https://git-scm.com/about/free-and-open-source) |
| SQLite amalgamation | 固定 SQLite 3.50.4，官方 `sqlite-amalgamation-3500400.zip`，SHA256 `1d3049dd0f830a025a53105fc79fd2ab9431aea99e137809d064d8ee8356b032`；两文件另核验历史 SHA3 | [SQLite 公共领域声明](https://www.sqlite.org/copyright.html) |
| MSVC、Windows SDK、系统 Cabinet 和 CNG | 已有 x64 MSVC/Windows Server 2025 托管环境，不能拷贝 Windows SDK 或系统 DLL 当候选资产 | [微软编译工具许可入口](https://visualstudio.microsoft.com/license-terms/)；[Windows 进程与资源 API](https://learn.microsoft.com/en-us/windows/win32/procthread/creating-processes) |
| libsodium | 既有生产候选验证器的本地批准装载；此轮不交付库、真实信任或生产密钥；隔离 Ed25519 走原有测试路径 | [libsodium ISC 许可证](https://github.com/jedisct1/libsodium/blob/master/LICENSE) |

Q02 的 EXT_PROCESS_START_KEY 来自 Windows 文档描述的类型，未分发第三方 ETL 或解析器源码。授权、撤销、原件及现场角色不在依赖包中。

Linux 实测工具：Git 2.56.1、Python 3.12.16（统一入口 SQLite 3.55.0）、Node 24.24.0、PowerShell 7.6.8、GCC/G++ 14.2.0（[GCC GPLv3+ 与运行时例外](https://gcc.gnu.org/onlinedocs/libstdc++/manual/license.html)）、OpenSSL 3.5.10（Linux Q02 验签；[OpenSSL 3.x Apache-2.0](https://openssl-library.org/source/license/index.html)）。Windows Q02 用系统 CNG，不靠 Linux OpenSSL。编译目标的 SQLite 仍是另行固定的 3.50.4。
