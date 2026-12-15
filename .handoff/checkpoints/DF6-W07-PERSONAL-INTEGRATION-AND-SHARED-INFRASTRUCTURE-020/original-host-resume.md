# R20 原机复现与边界

在可信、全新的普通测试工作目录中放入同一归档版本的 `held_acl_r20.py`、`test_held_acl_r20.py`、`file_observe_held_r20.py`、`test_file_observe_held_r20.py`。另按固定 FILE commit `9614e958635f96224b3afe80d98f85e420347082` 取得 [native_original_handoff.py](https://github.com/eleancorleone-png/DistillFlow/blob/9614e958635f96224b3afe80d98f85e420347082/personal/w07-q03-file-greenfield-r1/native_original_handoff.py)，Git blob `51378fef8f78f05d5e1c2f79d46b66a514a69538`，LF SHA-256 `9fcbb807a153a8ba50e8d9fe4f8dbd8df5927b9feff1e7c439fde2ad9d62dbcf`。用 Windows Python x64 运行：

```powershell
python -B -I -S test_held_acl_r20.py
python -B -I -S test_file_observe_held_r20.py
```

两个测试建普通小文件，拒绝对象或摘要不匹配，关闭各自拥有的测试句柄。生产源码不作 ACL 写入、角色注册、转交句柄、采集或提交。若暂存清理报 WinError 32，保留失败记录并核实仅测试文件的占用；一次针对性复验可使用既有可信独立的短暂存目录，环境变量只限运行进程，不改 ACL。不要因成功复验推断首败内部原因。

现有正计数载体、生产角色准入、现有槽及全部冻结标准不由这两个入口改变。实际部署时由已具备资格的调用方传入真实持有句柄及独立基准；本归档只验证比较器，没有提供这些身份或生产签发。

## Q02 应用读终态 → 既有计量观察

在同一归档取 `held_read_r20.py`、`observe_finished_fixture_r20.py` 与两个测试，并在新的暂存目录中放入上面已固定的 `held_acl_r20.py`。另取固定 [Q02 R19 reader](https://github.com/eleancorleone-png/DistillFlow/blob/60a182bc72db8411d64463e9760b95e514124987/.handoff/model-tools/q02-personal-r19/personal_read_r19.py) SHA `1560c264f399323e2ebad6c7485598b3c58379f53ca95c41e50a2fa66812377d` 同样放入暂存目录。另保持未修改的 W06 R1 `963685eecf5599109d6c8837c550fdc153bff5fc` checkout。用 Windows Python x64：

```powershell
python -B -I -S test_held_read_r20.py
python -B -I -S test_observe_finished_fixture_r20.py W06_CHECKOUT STAGED_SOURCE_DIRECTORY
```

回放使用独立临时普通文件与临时 SQLite，仅 `Meter.observe`，对供应商、生产账本和正式计量没有影响。
