# R20 共享保护观察与 Personal 集成

本轮在原机的普通隔离文件上接通了 **共享 Windows 持有句柄观察 → FILE 既有原件身份核验**。这是候选级产品组件接线，不是部署了独立信任域或启用了正式 FILE。真实资格新增 **0**，正式验收新增 **0**。

- 共享组件用 `GetSecurityInfo` 从借入句柄取得 Owner/Group/DACL，拒绝身份、读取权或描述符不符，不调整原机权限。[6 项原机回执](held-acl-original.json)。
- FILE 复用固定原件身份函数，在同一借持句柄上联接共享描述符检查。独立冷审提出应在首次原生调用前校验句柄输入，已整改；[最终 5 项原机回执](file-held-original.json)。整改版首跑在 D 盘夹具清理时 WinError 32，原机留有失败记录；同源码切到已有短暂存目录复验通过，根因未核实。未启动 ETW，三端口保持未部署，未取得真实正丢失。
- Q02 复用 R19 NativeRead，在同一借持句柄核对对象和权限描述符，然后把 0.1 与新的 0.2 候选终态接到 W06 本地计量观察入口。错摘要/缺终态不提交计量；0.1 不接纳 0.2 wire；记录绑定准确意图，重复投递只比对，不重读源文件、不结算。[持有读 7 项](q02-held-original.json) · [跨组件 10 项](q02-meter-original.json)。这可供应用读接入，未覆盖 W06 的 SQLite 读取或整文件摘要。
- Q02 Windows C 路线 [0.2 修订候选](Q02-PERSONAL-0.2-DRAFT.md)逐条替代原入场 L01–L07 的实现形式，但不改变旧契约或扩大观测范围。新版未生效，未观测保留 UNKNOWN，不推断物理 I/O 或硬时限。
- Q04 [未来资格附款](Q04-PERSONAL-FUTURE-QUALIFICATION-0.1-DRAFT.md)仅在未来准确范围、实际 B 证据及正式精确 C 都具备后可采用。旧案 UNKNOWN/HOLD 保持，没有真实角色、正式 NC05 或 Candidate。[五接口绑定对账](q04-provider-binding.md)区分真实权威与原生密码库。
- Q01/RT 没有新增同版本真实提供者或现场证据，不混链、不重跑旧诊断。

[共享角色和剩余资格](shared-role-integration.md) · [原机回放入口](original-host-resume.md) · [逐项差异](remaining-engineering-gaps.json) · [验证与失败记录](regression-results.json) · [独立复审](independent-review.json) · [生命周期](self-assessment.md)。R18 固定 232 项源码和 31 个分组仍有效；此次隔离新增分组不等于重跑历史整体或取得新生产基线。
