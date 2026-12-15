# R25 共用信任边界与接入顺序

| 条件 | FILE | Q04 | Q02 Personal |
|---|---|---|---|
| 当前角色和访问 | 同一实际持有句柄、Token/描述符固定值、Authz 否决；四阶段当前授权。 | 冻结原生 ABI、当前声明、同次借租、角色专属发布对象；不复用 Python 否决来代替 C ABI 的独立签发。 | 现有 W06 当前项目和主体、活动代次；应用许可不自动成为外部源对象或观察者资格。 |
| 中断/恢复 | 本机订单和交付日志各有防重证据；缺失组合为 UNKNOWN。只有受保护的相同日志与外部可信恢复条件成立才可作更强判断。 | 原生短寿命借用与一次性复核、真实当前 broker 与固定策略；旧案 UNKNOWN/HOLD 不追认。 | CAS 与 Meter 是两次提交；只读对账两条原记录，缺任一 UNKNOWN；不能自动补计量、重提交或重读。 |
| 不可由软件自行提供 | 经认可的独立授权/撤销、日志保护、原件保管和观察、真实同次正损失。 | 各角色的独立当前权威、公钥根的真实批准、受保护保管及控制发布材料。 | 实际范围清单、保护/连续性证明、独立观察、准确版本决议。 |

复用 Windows [AuthzAccessCheck](https://learn.microsoft.com/windows/win32/api/authz/nf-authz-authzaccesscheck) 对描述符的检查，和既有持有句柄实际访问掩码；它不是审计/当前撤销的签发服务。[SQLite 写事务](https://sqlite.org/lang_transaction.html) 只序列化同一个数据库的竞争写入，不能替代外部权限更新的真实顺序或主机恢复证明。沿用固定 [libsodium 签名原语](https://doc.libsodium.org/public-key_cryptography/public-key_signatures)，不另造密码、角色或信任根。

实际隔离路径先冻结 SRC/厂商库，再走当前态否决、同次载体与恢复验证。发布条件不足时保持拒绝，不运行 NC05、生产 ETW、真实 STOP、切槽或未知重试。旧 FILE C1083 属于仍不可重建的旧路径；本轮新版 B23 交付不消费缺失头，不把缺失从历史记录删去，也不把新版隔离通过当旧整条链已重建。
