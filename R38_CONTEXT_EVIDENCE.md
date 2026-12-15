# W07 Personal：只读核对来源坐标与调用记录

用 R36/R37 已保留的审阅件、原 FILE/Q02 安装与清单、现有 DeepSeek 账本。清单摘要和审阅件摘要来自既有交付记录，不要对当前任意文件临时取哈希代替独立保留的销钉。报告只能新建，不会发送请求或读取 API Key，不更改预算、账本和源码。

```powershell
python -B -S -m distillflow.context_evidence_cli --spec $spec --manifest-sha256 $manifestPin --ledger $ledger --review $review --review-sha256 $retainedReviewPin --out $newReport
```

如确实授权逐一复核当前已选原件，把 `--source-root $declaredProjectRoot` 追加在命令末尾。它不扫描目录。若已选当前文件缺失、越界、有链接、读不到、字节长度或内容与留存版本不同，则当前判断保持 HOLD；报告仍能保留历史请求/回执判断。未指定源根目录就明确 UNCHECKED。匹配只代表本次受控读回，在场权限与留存安装范围不代表后续真正授权。

- `logical_reads` 的半开区间含已选源码字节位置、UTF-8 **未转义内层 prompt** 字节位置及来源、快照、字节摘要。不是 wire JSON 字符位置、事发时独立观察队列、物理 I/O 或片段 Token 归属。
- `BOUND_TO_PROVIDER_COMPLETION` 仅表示重建请求精确匹配持久回执，且选定的尝试用量无已发现歧义，不表示模型回答正确。重复、缺少、未决等状态不会按零计或自动重发。
- SDK `reconcile_usage` 在一笔只读账本事务中核对调用者给定的本项目尝试 ID；同一账本的重复 provider 回执冲突保持 HOLD。有限范围的总计不代表从账户侧发现全部调用；这也不是实际账单。报告不含正文、裸标签或本机路径，但散列/摘要不等于匿名。
- 不自动采用跨轮缓存或旧授权，不改变旧 Q01/Q02 ETW 测量边界，不声称本轮完成 W07、独立配对 E03 或 V1。

R52：R38 CLI、R39 SDK 回放与 R36 丢审阅件后的命令共用只读的同次回执和全账本唯一性校验。底层 `reconcile_context(...)` 默认是历史坐标诊断；应用消费方用 `with_usage=True` 把 `complete` 限定为坐标与同一回执用量均成立。报告仍分开 `context_evidence_complete` 和 `usage_receipt_binding`；同一服务方标识出现歧义，坐标可以匹配，用量不得计入合计。两个只读账本事务不是两个独立观察者。
