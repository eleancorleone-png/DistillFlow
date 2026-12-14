# Q04 个人版：首次登记准备与六接口闭合清单

状态：**HOLD，不授权执行。** 仅离线 R4b 准备夹具、复审与出处索引。真实登记 **0/5**，原生提供方 **0/6**。现有“已登记对象回读器”不是首次登记入口。

| 首次登记所缺 | 可复用的证据入口 | 仍须提供的实际证据 |
| --- | --- | --- |
| 提供方及限定操作 | [NC05 release selector](https://github.com/eleancorleone-png/DistillFlow/blob/a34433175d88e36a6beffa329786fb4d271d53d7/.handoff/model-tools/q04-nc05-release-selector-r1/nc05_release.py) | 所有者来源与登记者认可的闭合 NC05 镜像、加载依赖和精确操作范围 |
| 执行身份 | [固定入口契约](https://github.com/eleancorleone-png/DistillFlow/blob/a34433175d88e36a6beffa329786fb4d271d53d7/.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h) | 实际普通执行者的主令牌与专用限制 SID，同次核对，不能复用已清理身份 |
| 签发者与信任根 | [登记租约契约](https://github.com/eleancorleone-png/DistillFlow/blob/a34433175d88e36a6beffa329786fb4d271d53d7/.handoff/model-tools/q04-nc05-native-registration-provider-r1/nc05_trusted_registration_read_lease_r1.h) | 签发主体与公根的真实来源、用途及撤销状态；注册公根不等于执行许可 |
| 观察者与保管端 | [只读就绪检查](https://github.com/eleancorleone-png/DistillFlow/blob/a34433175d88e36a6beffa329786fb4d271d53d7/.handoff/model-tools/q04-nc05-release-selector-r1/nc05_readiness.py) | 分离身份、保护位置归属和独立回读端；AEM 索引不是运行时证据 |
| 暂存主体与配置范围 | [首次登记模板](https://github.com/eleancorleone-png/DistillFlow/blob/a34433175d88e36a6beffa329786fb4d271d53d7/.handoff/model-tools/q04-nc05-release-selector-r1/nc05-personal-enrollment-request-r1.json) | 可核对的暂存身份、只限新隔离对象的精确清单、初始权限、撤销与处置条件 |

在提实际配置审批前，先拿到外层持久受理记录及最新权威记录。没有当前登记不是没有历史尝试。状态查询不证明 Windows 终态，空账本不证明从未执行。若历史不明，只读对账原尝试，不重发。首次登记、配置和运行须各自满足前置条件，不能把未来才生成的受保护对象回执倒填为登记输入。

六个真实接口分为 K 的来源与单次消费（2）、PR44 的现有传输实例授权（1）、W 的租约/确认/实际单次读取（3）。后续复用 [B2 无占位检查入口](https://github.com/eleancorleone-png/DistillFlow/blob/a34433175d88e36a6beffa329786fb4d271d53d7/personal/w07-q04-cloud-boundary-r2/release-inventory/release_inventory.py)，不重写，不拿测试提供方代替实际绑定。

## 复现本轮离线结构检查

在只有本目录两个 Python 文件的临时空间运行 `python3 -B test_preparation.py`。测试只使用合成输入；即使结构齐全，CLI 仍返回 HOLD/79。不提供真实证据导入、权威身份核验、原生链接或执行能力。[机器回执](./result.json)。

Windows 机制参考：[访问令牌](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-tokens)、[文件对象身份](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info)、[文件权限](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights)。同一控制域的本机证据不因此变成正式独立证明。

附：[历史证据来源契约](./prior_source_contract.json)和[合成组合检查](./test_prior_source_contract.py)。在同一临时目录运行 `python3 -B -m unittest -v test_prior_source_contract`；3 个测试方法内共 13 个向量，仍不会核实真实历史或放行。
