# W07 Personal：共享角色接入，不共享信任

本轮只接入读取证据原语，不生成授权或制造角色。原机实际在普通新测试目录上运行 [借入句柄校验](../../model-tools/w07-shared-r20/held_acl_r20.py)。调用者必须自己合法取得和保留具备 READ_CONTROL 的目标句柄；同一对象前后 FileId 稳定、Owner/Group/DACL 可读、描述符摘要固定。找不到所需访问、非基线对象或摘要不符即拒绝；没有按路径重开，也没有修改 ACL。参考 [GetSecurityInfo](https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-getsecurityinfo) 和 [DACL 返回语义](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getsecuritydescriptordacl)。

FILE 的额外观察入口 `compare_file_observer_sample` 在同一借用句柄上调用既有 `inspect_original`（拒绝目录与重解析点），再用共享组件比较另给的描述符固定值。候选以固定旧源码在原机验证；不读取原件载荷，不关闭借来的句柄，不提供签发、保管或读回资格。

不能把 DACL 摘要比较变成访问控制策略：它没有枚举有效令牌权限、组成员与继承、父目录改写权、SACL、已打开句柄、权限变化间隔或恢复权。在证据归档中只保存脱敏范围和摘要，不发布原机对象、SID 或描述符正文。真实独立资格仍待各线实证。

| 工作线 | 可复用 | 必须留在线内 |
|---|---|---|
| FILE | 现行 BR002–004、独立持有对象的读取与比对、只读回验、原槽/租约 | 当前签发与撤销，封存/读回资质，同代真 STOP+EOF+正 LogBuffersLost；签发、执行、保管/观察按现冻结独立性约束。 |
| Q02 旧 | 持有对象证据、现有串行共享槽 | 原始 ETL、输入/准入、原生作用前界、同代 STOP 和独立事件关联。 |
| Q02 Personal 候选 | Windows 文件标识、受保护证据读回思路 | 不使用 ETW 槽，不借用其它线授权；产品选定读入口、独立权威状态和防恢复重放。 |
| Q04 | 读取证据工具仅能为审阅提供独立输入，历史组件按角色复用 | 保护提供方、原生三角色无桩发布链、真实权威及独立进程/恢复身份、NC05 与 Candidate 分开。旧案不得重试。 |
| Q01 / RT | 公开验收后的保管/观察与诊断；RT 复用现有独占槽语义 | Q01 需要实际同版 q15/q16/G16/guard 与独立计量；RT 仍需资格化活控制、自然 drain、真实正 RT 损失，保留原模式位。 |

最短部署次序：先固定真实发行/撤销、最小权限执行、独立保管与观察的角色和各线作用域；以真实运行身份验证允许/拒绝及恢复权限边界；随后把 FILE 现成端口接入真实合格提供方。只有同次准入、共享租约及独立原件保护成立才允许作用。现有槽维持原状态，本轮不新建、不切换、不释放未知租约。历史 NOT_CONFIGURED 指实际待建设的身份与端口部署，不推定 Owner 应另提供历史资产。没有要求 Owner 重复提交本轮工程许可。
