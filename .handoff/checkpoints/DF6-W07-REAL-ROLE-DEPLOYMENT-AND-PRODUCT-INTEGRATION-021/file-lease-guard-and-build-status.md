# FILE 早拒与原机编译限制

[固定源码 commit adf15074b568](https://github.com/eleancorleone-png/DistillFlow/commit/adf15074b56809c2e2e9c7670a9a8d7798abe7d6) 的原生 `IdentityBoundFilePorts::bind` 在调用现行租约端之前拒绝空句柄及 `INVALID_HANDLE_VALUE` 两种 sentinel。对应回归断言拒绝没有调用上游、没有改变原有输出租约；有效替身仍进入同一个上游一次。这不是对任意非空句柄数值或真实角色资格的证明，不重写原三端口。

原机首次编译（精确 9614e95 的公开头链加 R21 源码改动）得到 C1083：CP008 固定 carrier 引用 `q03_file_observer.h`，当时暂存区无法取得已核原件。合法原件固定 SHA-256 `ed9b149326e0ba6d79fc1e6e0e4371ab495d5eb03694bf8d923932eaa7180301`，原 `Build-Q03FileComposition.ps1` 本身要求外来固定观察头；这是私有构建输入，不是允许使用近似桥或自制替身。

固定 64,988 B CP008 私有包摘要 `5deb9bec50a896cd632ccc8c636a301ae025c89b99d9e989317af9eeb82a2d30` 已在授权边界只读核对，22 件清单/对象中无该固定头或所需 CP007 观察对象。另一份固定 38,259 B CP007 私有包（SHA-256 `35f91a0f7cca851f89e988f8be21976fa6aabdf6f4be2cd26d02a3a991e6b3e1`）回读到了真实 17,007 B `q03_file_observer_007.obj`（`dcf858e85f88070882f6506ecb95b4724430a63fefd51394d74a6fce9bb0bf36`），但同一固定 `ed9b1493…` 头在清单和对象查询均无结果。旧对象不可用来编译新版适配器。公共固定树和本次限定项目工作区也未找到该确切头。这个结果只约束已核范围，不推定全局不存在，不要求 Owner 重复提供一个假设存在的工件。构建失败未归为运行失败，也没有以前版本的实跑代替 R21 回归。
