# Q04 保护提供方绑定对账

继承 R18 正式源码编译诊断与 R19 固定 libsodium 装载回执；没有重新下载或重跑旧依赖。R20 查核调用与约定，不改泛 Win32 BOOL 的非零语义、不补测试桩。

| 原机执行端未解析依赖（固定 R18） | 调用对象 | 真实绑定所需输入 |
|---|---|---|
| `df_nc05_trusted_borrow_controller_enrollment_byte_r2` / `df_nc05_trusted_confirm_controller_enrollment_byte_r2` | `lender_r15.obj` | 实际受保护 controller 登记、固定发布与端点、实际保留进程和当前主令牌；要求准入以后仍可独立复核。 |
| `df_nc05_custody_acquire_authenticated_registration_read_lease_r1` / `df_nc05_custody_confirm_current_registration_read_lease_r1` | `nc05_registration_cut_r1.obj` | 独立保管端提供与真实登记范围、代次和发布绑定的原件只读借用，并对同租约当前状态作独立复核。 |
| `df_nc05_qualified_registrar_ed25519_root_r1` | `nc05_held_registration_review_r2_c5287_candidate.obj` | 发布绑定且来自实际合格注册方的不可替换验证公钥；密码库和测试公钥都不能提供该权威。 |

固定诊断的执行器入口是 `executor_r15.obj:wmain`，现有独立作用所有权路径在 `nc05_ipc_client_byte_r2.obj`。该拓扑 LNK1120=5，无成品执行器装载。另有 controller 隔离负链接与 observer 无入口对象验证，不能将这些分开的历史结果拼成三角色正式发布图。没有新的合法注册来源，未进行真实登记或 NC05。共享描述符样本仅作独立输入一部分，不能授予身份、当前授权或证明保护完整。

依据：[R18 固定原机回归及负链接](https://github.com/eleancorleone-png/DistillFlow/blob/f74c584bed15b6259b030a6570d183619418c433/.handoff/checkpoints/DF6-W07-REAL-INTEGRATION-ACCELERATION-018/regression-results.json) · [R19 装载边界](../DF6-W07-CONTRACT-OPTIMIZATION-AND-INTEGRATION-019/q04-vendor-loader-and-future-scope.md)。
