# DF6-V1-INSTALLED-LOCAL-PROJECT-REOPEN-101

## 工程结果
0.81.0、固定候选 `380f296bc6dd7cbcc495808357a5cc2c982cd60e`。在 [GitHub Windows 安装见证](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50462947871/job/155706463379) 中，普通用户在同一无源码真实安装下创建两个独立命名的合成项目；关闭及旧可信观察进程退出后，凭新的授权在新进程重开，并仅回读原 ID、名称、修订。错项目、旧/不可用授权和重复创建均拒绝，重开前后受保护 head 与修订数据库字节一致。Windows 738/738；Linux 577 项通过、161 项平台跳过。仅 CI 临时构建，不发布包。

## 失败和修正
前三次 Windows 安装见证 failure 保留。前二次首次创建结果 UNKNOWN，不重放。第三次明确在管道连接前置失败，观察到受保护根存在但尚无项目状态；固定修正把服务器从 FILE_FLAG_WRITE_THROUGH 改为与异步 ConnectNamedPipe 匹配的 FILE_FLAG_OVERLAPPED，保持首实例、仅本地、原 ACL/主体校验；第四次以全新项目完成验证。

## 证据边界
- CI provisions the separate trusted Windows identity, launches installed client and supplies connection parameters; general owner-ready bootstrap/discovery and production deployment are not implemented or evidenced.
- Reopen is metadata-only from a closed project. No body, editable session, reused grant or file mutation.
- No installed Linux product claim. Post-commit receipt loss, contention, still-alive close producer and full protected-directory fingerprint were not independently runtime-qualified by the witness.
- No real data/model or original PC, package distribution, W07/Stage Seven acceptance or completed V1. 097 remains separate HOLD.

独立 A：9/10/7/9/9/9/10/9，CONTINUE；不触发 B。下一步：下一项优先审查正式安装能否由 Owner 显式、安全地配置一个可信的本地协调器和私有根，随后普通用户无需手填底层参数。这里只记录选题方向，不授权部署或权限扩张，不耦合 097。
