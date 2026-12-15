# R21 原机角色权限核验与产品接线

真实装入保护角色 **0**，独立资格新增 **0**，正式验收关闭 **0**。当前原机执行令牌能连接 Windows 服务管理器，但不能取得 CREATE_SERVICE 访问；系统未被调整，未启动采集、切槽、登记或重试旧案。

- [真实角色底座](role-integration-boundary.md)：沿用既有主令牌和持有对象采样，在原机用真实逐项打开来区分读取允许、变更拒绝、共享冲突不确定。只对普通合成夹具，本机 [8 项结果](role-rights-original.json)；[SCM 实际权限结果](scm-access-original.json) 不等于“全机没有可用角色”。
- **FILE：** [原生入口源码](https://github.com/eleancorleone-png/DistillFlow/blob/adf15074b56809c2e2e9c7670a9a8d7798abe7d6/personal/w07-q03-file-greenfield-r1/file-reader-lease-adapter.h) 在租约提供端之前拒绝空句柄和 `INVALID_HANDLE_VALUE`。首跑原机编译报 C1083，缺固定私有 `q03_file_observer.h`；未用替代头，未声明通过，真实三端口仍未部署。[源码与编译记录](file-lease-guard-and-build-status.md)。
- [Q02 与 V1 正式原文对照](q02-v1-prd-and-product-coverage.md)：直接复核 FR-05 与 DEV-01，恢复选定读取、原文保持及代码库依赖定位的精确边界。不以本机 Meter 观察替代 SQLite 整 BLOB 或备份摘要，不把未知计为零，不改变旧 Q02；Personal 尚未生效。新增显式单项选择入口，连到 Win32 持有读取和 W06 观察，[原机 6 项](q02-selection-original.json)。范围外拒绝或 UNKNOWN，未全面接入生产工作区。
- Q04：登记原件读取增加同句柄光标约束，必须从 0 开始并完整到 480，拒绝不回绕、不重试；原机 MSVC 只编译到对象，未链接/执行。真实注册、保管租约、当前性核验及发布绑定的权威公钥仍未配置成可证的产品链。沿用 [R20 五接口对账](../DF6-W07-PERSONAL-INTEGRATION-AND-SHARED-INFRASTRUCTURE-020/q04-provider-binding.md) 和依赖证据，旧案保持 UNKNOWN/HOLD，未运行正式 NC05 或 Candidate。
- Q01 / RT：没有新增合法同版本生产输入。没有混用旧对象、发包、启动 ETW、将普通关闭作自然排空或改变现有未知租约。

[固定复现入口](original-host-resume.md) · [21+5 项状态对账](remaining-engineering-gaps.json) · [独立冷审](independent-review.json) · [生命周期](self-assessment.md)。R18 整体 31 组仍为固定基线，未声称覆盖 R21 改动后的完整产品。
