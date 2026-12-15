# Q02.PERSONAL.APP-READ.0.2 / P07-R24：片段入库回执丢失（拟议增补，未生效）

适用 [R20 0.2 草案 P03–P07](https://github.com/eleancorleone-png/DistillFlow/blob/f8bc713a7f0a2104f3ce1130b738720153881fe5/.handoff/checkpoints/DF6-W07-PERSONAL-INTEGRATION-AND-SHARED-INFRASTRUCTURE-020/Q02-PERSONAL-0.2-DRAFT.md) 下的 R22 选定片段经 [R23 attach_selected_context](https://github.com/eleancorleone-png/DistillFlow/blob/c94b1f563f46c1103775b8c38c8d9a8ea67769e5/.handoff/model-tools/q02-app-r23/context_state_r23.py) 调用 [W06 State.submit](https://github.com/eleancorleone-png/DistillFlow/blob/963685eecf5599109d6c8837c550fdc153bff5fc/distillflow/state.py#L349-L413) 的单次本地 put_artifact。限定证据处理规则，不替代 P01–P07、不改旧 Q02 HOLD_NOT_ARMABLE，也不把 R22-DRAFT 的 wire 改名为已生效版本。

## 拟议条文

1. 调用方在原尝试前持有项目、主体、存储谱系/代次、ACL 版本、提交前修订及选定意图的独立固定值。按原授权仅转移一次已获准源句柄。固定值不是授予读权限的凭据。丢失成功回复时，原尝试不重发，不另开源文件，不补写原终态。缺少可靠固定值则保持未知。
2. 在可确认的活动存储代次内，只读核对同次选读意图、返回量和摘要、单调时间及关闭记录，和同一 W06 视图内的精确命令、原请求摘要、预期 CAS 版本、原始结果、片段全量字节、来源标识及本地保留类别。项目、主体、存储代次、ACL、连续性高水位、原始记录或一致性任一不能证明，保持 HOLD；缺行不等于未作用。读入后其他项目修订不推翻已匹配的历史提交。
3. 匹配只能证明该片段的本地历史提交与预期一致；不授予新读、不结算、不证明当前正式资格。接收资格仍须有独立保管、人机权限及恢复连续性证据。跨存储不同步、回滚、跨机或保护不充分不得靠本匹配升格。

## 原需求与证据范围

沿用 [R21 核对的 PRD V1.0 正式段落语义](https://github.com/eleancorleone-png/DistillFlow/blob/1a1da5cb2b0fc6160cbb261f30a7761564ded867/.handoff/checkpoints/DF6-W07-REAL-ROLE-DEPLOYMENT-AND-PRODUCT-INTEGRATION-021/q02-v1-prd-and-product-coverage.md)，本轮不重新取得私有原文。

- FR-05：该路径只处理已选定片段的入库和事后只读核实。保留原上下文、可核验恢复、相关性、执行前依赖分析/预取及必要补读仍为产品要求。原有整 BLOB 校验和备份恢复的整文件摘要不变，本次不证明这些读取都受限。
- DEV-01：已知文件、对象和选定范围内的代码片段可以保存；文件、符号、版本差异与依赖定位尚非本入口能力。未观察的外部执行、其他数据库、缓存及工作区活动仍为 UNKNOWN。
- R19 请求上限不超过 8 KiB，仅限所选一次应用级读。当前新增查证会取回已提交片段全部字节并读日志，不在该原始 ReadFile 预算内，不能折算物理 I/O、全局预算、硬实时终止、Token 收益或旧 ETW/F0 证据。

## 当前验证及采用决议

原机在隔离临时库使用 W06 既有提交前/后故障回调；关闭重开 State、移除临时源后，提交前切断维持未知、提交后失回复能按精确命令只读核实，未重读源或重发命令。首次脚本的撤销分支与已篡改请求共用测试记录，不能单独说明撤销；最终版改为不同记录，先阳性再撤销。两版均在同一内存 FixtureAuthority 下，绝非跨主机重启、真实独立观察或可信防回滚。测试重放：将两个 R24 Python 文件并入 R23 验证过的扁平 Q02 暂存目录，使用 python -B -I -S test_context_reconcile_r24.py <固定 W06 归档目录>。

决定：DRAFT_UNADOPTED。尚缺完整产品入口清单及必要读取覆盖、真实受保护授权与预算/意图、独立保管和观察及可信固定值、跨重启/备份恢复后不复用证明、正式环境的完整计量范围和回执、对替代目标与剩余风险的独立技术复核以及标明准确条款、适用范围、证据、有效起点和旧状态保留的版本决议。仅代码冷审和本地回执不足以生效。
