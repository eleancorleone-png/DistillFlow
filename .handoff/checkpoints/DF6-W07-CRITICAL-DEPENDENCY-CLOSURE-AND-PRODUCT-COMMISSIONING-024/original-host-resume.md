# R24 隔离产品交付与接续

固定 DEV `ded76d970e82a6ff8af6571ef9a2df34059cc29c`、FILE `66bd3c10e5f7c687abfb05e1e1d301a0041fa614`；源码清单 LF SHA-256 `957aee456cee8fdd77669cd01766c3a5c071e5b676959e9f1e22256837128eec`。Windows x64 Visual Studio 2022 x64 Developer shell，CPython 3.11 x64（含 SQLite 标准库）、Node 与 PowerShell 7.3+。另需固定 W06 `963685eecf5599109d6c8837c550fdc153bff5fc`，W06 树 `3e1853c615883903cfbd83a430e933c801635596`。复用既有 R18 libsodium ZIP（SHA-256 `0bb510c1bc3dbcd2212f4be348ca97fc94f258658f5a40ec462b1fa8500ecb4b`），x64 Release v143 DLL 固定为 `cf020c31eb50f0979b040e2711adc59a50ac1a4873ab6bbae44e3f0a1869c5e9`。libsodium 许可 [ISC](https://github.com/jedisct1/libsodium/blob/master/LICENSE)。无新安装的包、服务或身份。

在干净的隔离复制目录并排放置 `dev/`、`file/` 两个精确检出和归档的 `offline-replay/`。为此进程配置已有可写、未重定向的短 ASCII 本地 TEMP/TMP 路径（不要使用有 `~` 短名称的系统默认值，也不改系统环境）。运行：

    python -B -I -S offline-replay/test_pin_contract_r24.py
    python -B -I -S offline-replay/replay_r24.py "<fixed W06 checkout>" "<fixed R18 ZIP>"

再以同一清单、保留的 R18 原始回执和运行结果执行 `verify_combined_receipt_r24.py`。不传真实凭据、原件或受保护生产路径。发布物是版本化源码和可构建隔离入口；没有发布生产安装包；无需重建 R23 B23 或旧 R3 历史 C++ 二进制。历史旧头文件缺口没有被本包覆盖。

## 真实接入前剩余条件

- FILE：部署有资格的当前授权/撤销时序端、原件保护及独立观察，保护签发配置和同次 journal 连续性。先核对三端口隔离与禁止篡改/重复，再在真实同次运行取相应冻结证据。历史 C1083 与新版软件接线分别处理。
- 共享：Windows [AuthzAccessCheck](https://learn.microsoft.com/windows/win32/api/authz/nf-authz-authzaccesscheck) 仅判断该上下文和描述符可授予的请求位；不是成功打开的句柄权限，也不能以 PID、SID/DACL 摘要或新签名标签证明独立性。保留现有角色配置边界及真实授予掩码校验，未知仍拒绝。
- Q04：接入真实保管当前态签发、严格静态发布策略及合格 registrar 公钥，保留控制端身份借用与复核现有 ABI，再做无测试桩三角色编译链接和实际角色隔离。使用已固定 Ed25519，不能用默认 Windows [CNG KSP](https://learn.microsoft.com/en-us/windows/win32/seccertenroll/cng-key-storage-providers) 的不同算法或测试钥匙换掉冻结信任根。旧历史 UNKNOWN/HOLD 保持；不执行 NC05，不激活 Personal B/C 草案。
- Q02：仅增加片段提交的只读核实。验证受保护原记录、跨恢复连续性和实际入口范围后，才提交适用版本采用决议。旧 Q02 不追认。
