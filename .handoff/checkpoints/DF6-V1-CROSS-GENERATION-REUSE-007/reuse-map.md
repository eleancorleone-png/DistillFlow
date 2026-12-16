# 实际跨代调用与可执行旧经验

AEM 固定出发点 `76ad44ec` 的覆盖是 `de9a117e`，定位了活动 005、产品 `cacd692b`、历史导航和适用边界；它的 reusable_assets 当时为空。通过 STATE 的早期 W01/W02/W04/W05/W06 索引、获准阅读的历史证据与固定产品 Git 路径追溯，实际复用如下。检查过的目录工具从未调用的，不记为产品复用。不能归属来源作者时仅记固定提交。

| 用处 | 固定早期源 | 当前调用 | 保留原因/边界 |
|---|---|---|---|
| W08 006 | [2aae970c](https://github.com/eleancorleone-png/DistillFlow/commit/2aae970c88aa43d1df653789144b64d5cc2125ca) · distillflow/state.py、distillflow/recovery.py | fixture_shared_memory_restart.seal → State.backup_project；RestartReview → recovery.preview_backup | 现有单项目只读恢复被实际调用，不启 writer，不从旧归档取权威 |
| W09 | [0c1a549a](https://github.com/eleancorleone-png/DistillFlow/commit/0c1a549a4c913b4b76a2ce76243b42b1bb3e963f) · distillflow/state.py | fixture_handoff → State.submit / W02 CAS、history、read | 只新增交接记录的序列，复用持久 claim，不另造恢复或账本 |
| W09 | [963685ee](https://github.com/eleancorleone-png/DistillFlow/commit/963685eecf5599109d6c8837c550fdc153bff5fc) · distillflow/intent.py | fixture_handoff → Source.capture / render_intent.payload | 精确字节和来源复用；旧试跑错误是调用了不存在的 .data |
| W09 | [12780ade](https://github.com/eleancorleone-png/DistillFlow/commit/12780ade69c35728a7419067c01987a3270175ee) · distillflow/channels.py | fixture_handoff → SyntheticRoute.evaluate | 实际走过已有限的路由策略，不接真实模型 |
| W09 | [ba65698d](https://github.com/eleancorleone-png/DistillFlow/commit/ba65698d7a4a17d29e9300653142cfcc92020bf5) · distillflow/synthetic.py | SyntheticRoute → EchoFixture | 最早的 Echo 合成适配器实际调用，仅公开固定输入 |
| W11 | [92c6742a](https://github.com/eleancorleone-png/DistillFlow/commit/92c6742a2e8b78908295e38196f53feaf2cc8a87) · distillflow/meter.py | fixture_evidence_review → IndependentCollector.reconcile | 复用早期封存计量的核对，不发布真实用量 |
| W11 | [d6ad98df](https://github.com/eleancorleone-png/DistillFlow/commit/d6ad98dfa89eb5d959201c9b8d4649ff54649414) · distillflow/r40_q01_observation.py | fixture_evidence_review → check_capture；W02 digest | 复用 W07 同次帧与源摘要校验；不重做采集，不从 STOP 推出实际资格 |

早期 DF5 的 DF12-AUD-04 同模型交接不能算成功，转为当前 W09“同一规范模型用另一通道也不得通过”的合成负例；DF12-AUD-03 缺独立物理观察不能作完整结论，转为 W11 缺证/串次/错摘要拒绝且 physical_tokens=null 的负例。**没有复跑历史原始语料或宣称等效**。同理，W04 曾有拒绝批次成员被重放升级，保留原 W04 R2 用例；W09 用额外确定性交错证明竞争者不会因幂等回执而重复求值。

刻意不拿现成的 W04 全作用域 reconcile_restart、R50 实际有状态保管、R54 能推进水位的 live review 来充当此处离线或任务级组件。不为本轮再造计量、授权、接管或资产管理系统。未找到需要合并的 DF5 历史源代码；早期合法材料仍保留。
