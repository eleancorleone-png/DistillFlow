# Windows：用已保管的项目快照提出 Python 单函数修改

从可信产品根目录运行，不从待修改项目导入代码。要求本地可控的独占目录、可信操作员和持续有效的 R31 安装、R32 当前清单；不要给 CLI 任何密钥参数。不会自动扫描目录、重新交付原件、执行补丁或覆盖源码。输出可能包含完整源码，保存在仅操作员可读的本地目录，不要加入 Git。

### 一、离线预览

在已集成 [FILE](FILE_PERSONAL.md) 和 [Q02](Q02_PERSONAL.md) 的应用中，把独立保留的 `pin`、已批准的 **仅当前版本** 条目元组 `entries` 与操作需求写成作业（不是新的交付任务）。保持原清单顺序，使用之前留存的 `manifest_sha256(pin, entries)`；不要根据外部不可信作业重算信任依据。

```python
from dataclasses import asdict
import json

job = dict(installation=asdict(pin),
           files={e.label: json.loads(e.current.delivery_json) for e in entries},
           task="Fix the off-by-one error: bump(i) must return i plus one.",
           target="app.py", symbol="bump", required=[])
with open(r"C:\DFReview\edit.json", "x", encoding="utf-8") as f:
    json.dump(job, f)
```

`files` 是应用明确批准的快照范围（最多 8 个 Python 模块，每个最多 8192 字节）；`target` 是其中一个逻辑名。把测试、调用方、约束等不能漏掉的模块名放入 `required`。默认 `advised` 无可靠收益证据时保留全部；`original` 强制全部；`candidate` 仅用于明确选择的评估，仍可能回退。CLI 不导入未经对账的经济反馈。输入输出使用本地固定磁盘绝对长路径，不用链接或别名。

```powershell
$job = @('--spec','C:\DFReview\edit.json','--manifest-sha256',$savedPin,'--context','advised')
python -B -S -m distillflow.edit_cli preview @job --out C:\DFReview\preview.json
```

预览无网络、无需账本。人工核查 `request_utf8`（将发送的精确 UTF-8 JSON 请求）、必要上下文和敏感性；`request_sha256` 对应该字符串编码后的字节，不是整个预览文件。仅内容确认为公开并获准发送时继续。

### 二、一次发送，人工审查

复用持续维护的 R34 账本并事先核实资费和预算，进程通过既有安全配置取得 `DEEPSEEK_API_KEY`。仅新任务分配一个稳定且非秘密的 `$newAttempt`，跨重启保留。复用上一步的 `$job` 和审阅过的摘要 `$reviewedRequestSha`。

```powershell
$account = @('--ledger',$currentLedgerPath,'--attempt-key',$newAttempt)
python -B -S -m distillflow.edit_cli send @job @account --approve-public-request $reviewedRequestSha --out C:\DFReview\review.json
```

保留控制台输出的工件 SHA-256。只有退出码 0 且 `PROPOSAL_READY` 才得到结构通过、**语义待审**的提案。核实工件摘要、`source_sha256` 与实际文件仍一致，以及 `proposed_utf8` 编码字节与 `proposed_sha256` 一致。以完整提案为准，`diff` 仅展示。费用是估算，不是账单。

发送前独占创建输出并落盘 HOLD。中断、文件缺失、内容损坏、拒绝或结果不明时都不能以此推定未发送。不得自动重试或换键重发。可在相同产品版本、同作业和账本下离线核对：

```powershell
python -B -S -m distillflow.edit_cli reconcile @job @account
```

此命令用已保管快照重建原请求，做只读的同次坐标与全账本回执对账，不读取密钥、不发请求、不恢复提案。只有 `usage_receipt_binding: true` 才输出该次服务方用量和费率区间；重复服务方回执、跨两次读取得到的回执不一致或 UNKNOWN 时，用量和预估价格为 null，不计零。即使账本 COMPLETE，也仅代表该笔调用完成，不能从摘要还原提案；此入口返回 HOLD / 退出码 2，不否定仍完好的原工件。按原有信任边界，不能检测整机共同回滚。
