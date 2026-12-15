# R22 原机最小复现

FILE 只读借执路径固定在 [7d83dd2c540a](https://github.com/eleancorleone-png/DistillFlow/commit/7d83dd2c540ac4260acb25c7f0925754924fdbc5)，以 R21 文件源码 `adf15074b56809c2e2e9c7670a9a8d7798abe7d6` 为父，保留既有 C++ 两种 sentinel 整改。沿用 R18 已固定的 FILE 子集目录布局，换入新 branch 的两份 Python 实际源码和新增测试。只在可信的空暂存目录运行；生产原件和捕获槽都不需要也不得用作输入。

进入 `personal/w07-q03-file-greenfield-r1`（保留祖先 `.handoff/checkpoints` 使固定依赖可查找）后：

```powershell
python -B -I -S test_readonly_loan_r22.py
python -B -S test_file_original_custody.py
python -B -S test_native_original_handoff.py
```

Windows x64 Python，普通本地测试文件，使用本机正常独立暂存目录。第一组测实际读、拒绝可写和可继承借柄；第二组是受影响 Python 保管回归；第三组由普通子进程验证只读传递、游标及闭合。不得把同一登录身份下的跨进程测试当实际独立角色。对象权限未知时，返回 HOLD，不自动重发。

若需产品化部署，沿用 [无新增服务设计和最小角色条件](service-free-role-integration.md)。不要为了运行此回归新建账号、服务、真实端口或捕获；同一执行令牌的 SCM 权限结论已在 R21 验过。

Q02 新路径：同目录暂存 R22 `selected_native_context_r22.py` 与其测试，以及 R20 固定 `held_acl_r20.py`、`held_read_r20.py`、`observe_finished_fixture_r20.py` 和 R19 `personal_read_r19.py`。使用干净 W06 checkout `963685eecf5599109d6c8837c550fdc153bff5fc`，在 Windows x64 运行 `python -B -I -S test_selected_native_context_r22.py W06_CHECKOUT`。候选是显式所有权转移的打开对象和单窗读，保持原完整对象、外部 UNKNOWN 和观察不上账。Q02 新记录使用单独草案标识，不偷换旧 wire。未提供抗删除/回滚的权威状态。

FILE B：把 R22 `file_observer_b_r22.h`、`file_observer_b_r22.cpp`、`test_file_observer_b_r22.cpp` 同目录暂存，在 x64 VS Developer Prompt 下用 `cl /nologo /std:c++20 /EHsc /W4 /c file_observer_b_r22.cpp /Fo:observer-b.obj` 及同样参数编译测试为 `observer-b-test.obj`，然后 `link /nologo observer-b.obj observer-b-test.obj bcrypt.lib advapi32.lib /OUT:observer-b-test.exe`。仅运行新的测试程序，它创建并清理自己的普通小文件，不消费真实槽。公开源码、原机产物哈希和日志索引固定；不上传私有头或其替代假件。
