# 19:46 · 语义准确性文献转为两条 V1 规约的有限反例

Owner 提供十项参考，优先复用 [FRET](https://ntrs.nasa.gov/citations/20200001989) 的受限可读表达与可检查语义、[nl2spec](https://arxiv.org/abs/2303.04864) 的原话定位、[IronSpec](https://www.usenix.org/conference/osdi24/presentation/goldweber) 的规约变异思路，以及 [双向候选比较](https://proceedings.neurips.cc/paper_files/paper/2024/hash/6034a661584af6c28fd97a6f23e56c0a-Abstract.html) 中将符号比较与原意对读分离的思路。不采用相似度当正确性，不为有限布尔轨迹安装 Z3，不新建自然语言自动编译系统；其余建议保留在原参考中，不声称逐篇验证。

独立席先对 141 原话及 142 证据的两个具体情形给人工判据，再把时序、版本和保管资格映射为有限布尔条件。参考条件和链接固定在[可执行试验](https://github.com/eleancorleone-png/DistillFlow/tree/923e67316241753628d24757659eb988a9ccbeca/tools/experiments/v1-semantic-counterexamples)。［工程-现实边界］事实尚未取得的输入仍 UNKNOWN；枚举仅针对已知真假假设的轨迹，未验证真实授权时序，未执行 V1 宿主、独立保管或真实模型。

[GitHub 结果](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50621067262/job/156198612637)：对 64 条接力与 192 条保管有限轨迹、六个规则变体，程序在两个方向找到反例。例：把选择时授权当读取时授权会误放；把任何授权变更当撤销又会误拒仍覆盖同一目标的新授权；首字节/错次原件会被错误算作完整；指定品牌或 Windows 则可错误拒绝满足相同保证的合成反例。计数仅描述这一有限输入域，不是故障率、真实风险或提效测量。结果已固定供比较下一条实际建议的规则，避免重复讨论误写；不因本次对照增加审批环节。实际两条路线仍需具体获准环境和独立证明。
