# Windows：审阅后在私有副本中应用与验证 Python 修复

这是 [R36 提案](R36_EDIT_CLI.md) 的离线后半段。**不会重新请求模型、写回源文件或发布到正式工作区**。仅从可信的产品安装目录运行，不在待修复项目内启动 Python。测试只支持受限的单个整数纯函数，不能执行 shell、模型命令、任意项目测试或导入项目模块。调用者、安装、解释器、磁盘和私有工作目录可信；不得将当前进程权限隔离与完整 OS 沙箱混为一谈。

## 1. 准备并审阅

保留 R36 的原始作业、R32 清单独立摘要 `$savedPin`、原账本 `$currentLedgerPath`、状态为 `PROPOSAL_READY` 的完整审阅件以及**当时控制台**返回的 `artifact_sha256` 值 `$savedReviewPin`。不要用后来读到的文件自行重建授权。缺失或损坏时按 R36 只读对账，账本中回答摘要不能恢复提案。不要重发。

例：`blocks.py` 里的 `def blocks(size): return size // 512` 应向上取整，不满 512 字节也要占一个块；只改这个函数体。为这个具体任务**独立编写并审阅** UTF-8 文件 `C:\DFReview\cases.json`：

```json
{"symbol":"blocks","timeout_ms":5000,"cases":[
  {"args":[0],"expected":0},
  {"args":[512],"expected":1},
  {"args":[513],"expected":2}
]}
```

测试数据可含 `{"args":[-1],"raises":"ValueError","message":"negative"}`。必须有预期正常返回，包含能在原版复现的失败用例和至少一条防回归哨兵。验证仅对批准的输入与断言成立，不保证所有输入均正确。被测模块仅含一个无装饰器的普通函数；支持整数参数、整数算术、比较、条件和有限的 `ValueError`，不支持任意 Python。

## 2. 独立批准具体补丁和固定测试

预先创建独占私有目录 `C:\DFPatch`，在源项目及所有证据路径之外；保留其内容，不重置或用旧备份覆盖。使用相同的稳定事务号和同一目录处理一次修复。全部路径使用本地绝对长路径，不接受链接或别名。`--source-root` 必须由可信操作者声明真实原项目根目录，不能虚报为更窄的目录。源文件必须在该根内；私有目录不能与项目根重叠（不互为子目录）。逻辑目标标签并非文件路径，必须另外核准 `--source` 对应的物理目标。原始文件内容必须仍等于 R32 快照。

```powershell
$id = @('--root','C:\DFPatch','--transaction-id','blocks-001')
$inputs = @('--spec','C:\DFReview\edit.json','--manifest-sha256',$savedPin,
            '--ledger',$currentLedgerPath,'--review','C:\DFReview\review.json',
            '--review-sha256',$savedReviewPin,'--source-root','C:\Project',
            '--source','C:\Project\blocks.py',
            '--policy','C:\DFReview\cases.json')
python -B -S -m distillflow.patch_cli preview @id @inputs
```

核对完整 `proposed_utf8`、目标函数、原件、变更差异、私有目录和所有测试数据。预览不会发起模型调用、应用或执行测试。保存 `intent_sha256` 为 `$savedIntent`。只有分别明确批准该补丁在副本中应用、该测试策略在原版与候选上执行，才手工传入预览中的 `apply_sha256` 与 `test_sha256`。它们是操作绑定摘要，不是签名或身份证明；不要把预览输出自动管道到执行命令。项目权限或 R36 发送许可都不能代替这两项批准。

```powershell
python -B -S -m distillflow.patch_cli execute @id @inputs --approve-apply $approvedApply --approve-test $approvedTest
```

只有 `VERIFIED` 返回私有候选。检查结果和文件摘要后再交付；正式工作区写入不在本命令范围内。输出、测试和候选可能包含敏感项目数据，勿公开。失败恢复针对私有受控对象，并非撤销操作者后续工作区修改。

## 3. 丢回复、中断或状态异常

```powershell
python -B -S -m distillflow.patch_cli status @id --intent-sha256 $savedIntent
python -B -S -m distillflow.patch_cli recover @id --intent-sha256 $savedIntent
```

先只读查询，确认进程已经中断后再恢复；这两项不依赖模型、原审阅件或密钥，不重跑测试。退出码 0 表示预览正常或候选已验证，其他状态均不能交付。恢复成功的 `RESTORED` 也不是修复通过。未知、损坏、冲突时保持暂停并保留目录及原始回执，不换事务号、不重发、不删除日志。无法防御管理员篡改、恶意并发、事务状态与私有副本共同回滚或活动内存还原。
