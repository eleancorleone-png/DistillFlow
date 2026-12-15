# 真实角色接入与原机权限边界

本轮的实际新增底座是对已持有的 NTFS 普通对象使用当前运行身份进行**只开不写**的逐项授权观察。复用 R20 对象/描述符固定和既有 Windows 主令牌采样器（只复用采样，不调用另外工作线的准入）。匹配本机运行时的主令牌 SID、完整性与提升位、会话、TokenId、AuthenticationId、ModifiedId；拒绝当下线程冒用/无法确定，逐项观察前后再次核对。对同一个持有对象请求 READ_DATA、READ_CONTROL 及个别可造成写/删/改权限的权利，立即关闭新句柄；不写入、不带删除选项。只把系统错误 5 记作本次 ACCESS_DENIED；共享冲突等其他返回保持 UNKNOWN。依据 [Microsoft ReOpenFile](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-reopenfile)、[TOKEN_STATISTICS](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-token_statistics)。

在原机普通隔离文件上，已有读权及写权的身份没有被误判为只读；仅在测试文件上配置 WD/AD 拒绝，真实系统拒绝两项、保留读取且测试数据未被改动。该测试结束时去掉了它自己加的临时拒绝，没有改既有 ACL。未做所有出站写权限都拒绝的合格角色正例，不能从局部拒绝反推正式只读角色。此处不证明父目录、继承/复制句柄、整机或跨恢复权限、不间断令牌状态；也没有定义或新增冻结角色门。

原机提供了新一条实际平台约束证据：[SCM 访问观察](scm-access-original.json) 在普通合法执行入口中取得 CONNECT，但请求 CREATE_SERVICE 权限得到 ACCESS_DENIED。没有尝试创建、切角色或提权。该结果按 [OpenSCManagerW 文档](https://learn.microsoft.com/en-us/windows/win32/api/winsvc/nf-winsvc-openscmanagerw)只界定当前令牌，不证明原机没有其他已合法配置的服务或可用的独立域。现有工程授权已足，不再将 Owner 工程批准登记为障碍。

有真实保护来源时应先根据本线既有冻结证据配置相互约束的签发/撤销、作用角色与受保护保管和独立回读；现有实现使用明确独立的 authority/revocation/terminal/readback 签名身份与公钥，不能把它简化为 DACL 样本，亦不能把该签名身份数直接转成机械的 Windows 账户数要求。原机要求证明真实角色权限、独立控制及恢复能力、同次持有与回执。FILE 缺相应真实安装及证据，保持 HELD；Q04 不沿用 FILE 信任，仍缺自己的现行注册、保管租约及权威根。任何未知历史或未知占用都不重试。
