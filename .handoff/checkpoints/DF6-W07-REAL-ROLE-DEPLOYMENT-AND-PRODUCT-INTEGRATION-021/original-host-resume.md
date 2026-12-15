# 原机最小接续

1. 使用固定 R21 新源码和 [R20 基线](https://github.com/eleancorleone-png/DistillFlow/tree/f8bc713a7f0a2104f3ce1130b738720153881fe5)。在可信的空暂存目录放入 R21 同目录的三支脚本，另取 R20 原件 `.handoff/model-tools/w07-shared-r20/held_acl_r20.py`（SHA-256 `916b120280abfc5bc28fbb8a57c23ce53685332a8e50834b1ec5d36dd533357f`）与 `.handoff/model-tools/q04-nc05-held-primary-probe-r1/q04_held_primary_probe.py`（严格 LF 字节 SHA-256 `95d033965afd3fddfd5ac0d9c49c57a0e8b9c4da7f747cd8b9569e6da8c01b10`），放到脚本同目录。加载时对旧采样文件校验，不启动原 NC05。
2. 从正常授权运行入口执行 `python -B -I -S scm_install_capability_r21.py`。仅查询本机当前令牌能否获得服务管理器的对应权限，关闭句柄后退出；不创建服务或用户。R21 实测当前身份可连接但创建访问被拒绝，不无目的复测不变令牌。
3. 仅对新建普通夹具运行 `python -B -I -S test_role_rights_r21.py`；测试在临时目录创建一个普通文件，暂变更该文件的两项写拒绝，随后恢复并清理，未触及真实原件或用户既有目录 ACL。复现实验的数据隔离与正式部署资格分别登记。
4. 原机真正接续应复用真实或后续合法安装的保护端，把本次有效权限结果与经独立批准的本线令牌、对象/持有关系、对应信任源、恢复权限和阻断验收条件一起核验。没有实际独立身份与保护时，不签发试探许可、不尝试切换、不运行真实捕获。FILE 不追认旧零计数或合成正计数。

5. Q02 选择入口把 `workspace_selection_r21.py`、其测试、固定 R20 的 `held_read_r20.py`、`observe_finished_fixture_r20.py`、`held_acl_r20.py` 及 R19 `personal_read_r19.py` 暂存同目录，使用未改的 W06 `963685eecf5599109d6c8837c550fdc153bff5fc`：`python -B -I -S test_workspace_selection_r21.py W06_CHECKOUT STAGED_SOURCE_DIRECTORY`。只对合成读与独立临时账本；JSON 标签不是原机证明，宿主由实际运行回执定位。
6. FILE 已有精确 [源码测试](https://github.com/eleancorleone-png/DistillFlow/blob/adf15074b56809c2e2e9c7670a9a8d7798abe7d6/personal/w07-q03-file-greenfield-r1/file-reader-lease-adapter-test.cpp)。 native build 必须提供合法经核的私有观察头 SHA-256 `ed9b149326e0ba6d79fc1e6e0e4371ab495d5eb03694bf8d923932eaa7180301`（其余来自此前固定来源）；没有该原件，就保留源码整改及 C1083，不用假头或旧二进制替代。

7. Q04 只读光标检查在原机用 MSVC `/TC /std:c11 /c`、R18 已验证且不再获取的官方 libsodium ZIP（`0bb510c1bc3dbcd2212f4be348ca97fc94f258658f5a40ec462b1fa8500ecb4b`）的 include，以及固定 `.handoff/model-tools/q04-nc05-held-registration-review-r1` 和 `.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/B` include，编译为未链接对象。不会通过替代签发者让正式产物表面可用，也不改历史 CP004 基线、NC05 或 Candidate。
