# W10 L0：在已安装候选里实际复用早期资产

固定候选 [`7724af41028cf91f206d647630dbe995300fec37`](https://github.com/eleancorleone-png/DistillFlow/commit/7724af41028cf91f206d647630dbe995300fec37) · [四项 Actions](https://github.com/eleancorleone-png/DistillFlow/actions/runs/49930306620) · 包 0.7.0，双平台 SHA-256 `2bc32bc808ec128251e3c44157a9af71e4c0956e4f0a9e767dc1a49c03b6fa34`。Windows 普通用户 481 原生测试通过、实际安装及调用；Linux 非 root 实际安装，337 测试通过、144 平台跳过。

实际使用 [早期 W06 固定测试](https://github.com/eleancorleone-png/DistillFlow/blob/963685eecf5599109d6c8837c550fdc153bff5fc/tests/test_W06.py) 中的 **42 个公开合成字节**，在原 W01 占位文件 `research.py` 加一条受控 L0 入口，通过 W03 已有 caller-supplied、一次性读取票据真实读取并取回执，再复用 W06 的来源绑定和 JSON 渲染。未重写索引、授权器或渲染器。两个各自授权的固定装配产生相同来源及渲染摘要；13 个拒绝或中断场景包括错 scope/版本/摘要、重放、过期、撤权及读后渲染阻断。读前拒绝未发起获准读；已读后 HOLD 保留真实合成读回执，不返候选。

只验证隔离合成工程路径，没有外部研究、真实数据/模型、网络遥测或正式资格，未开放实际 W10 跨来源 UI、未使用原机或 OD02。保留 W08/W09/W11 与 RT 回归。详见 [固定用例](integration-receipt.json) · [独立评价](independent-review.md) · [下轮](next-execution-prompt.md)。
