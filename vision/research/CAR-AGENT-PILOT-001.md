# CAR-AGENT-PILOT-001

Date: 2026-12-19
Status: REPORTED_MINIMAL_PREFLIGHT_PASS
Evidence class: Owner-transferred Work report; independent CAR controller readback not performed by archiving session.

## Objective
Reuse CAR to test autonomous management of isolated native execution and blind-review subtasks without consuming the main DistillFlow Dot or purchasing additional resources.

## Reported results
- Work elapsed time: 118 seconds (displayed duration, not independent timing).
- Two execution seats and one blind-review seat created with parent conversation history inheritance disabled.
- Platform reportedly showed both execution seats running concurrently; actual tool-call overlap unknown.
- Manager and a history-disabled probe subagent discovered and invoked CAR synthetic claim tooling.
- Each seat received its own seat credential; controller credential retained by manager.
- All three seats reportedly claimed and submitted successfully on first attempt.
- Manager reported CAR readback matched subtask results: A: 7 + 5 = 12; B: 9 + 8 = 17; two anonymous answers scored 1 each.
- Reported final CAR state: SCORED. No lock or reveal performed.
- No main Dot invocation, extra purchased quota, paid API or safety-check bypass reported.

## Owner-transferred original report (public-safe transcription)
Worked for 1m 58s

CAR-AGENT-PILOT-001 通过最小合成预检。 我作为独立管理 Agent，复用现有 CAR，自主调度了两个隔离执行席和一个独立盲评席。三个席位均完成，CAR 控制端回读的原文与子任务回报一致。

实验 ID [redacted for public archive]，最终状态 SCORED。

| 核验项 | 实测结果 |
|---|---|
| 发现并调用 CAR | 管理会话和一个关闭历史继承的探针子代理均成功调用合成任务领取工具。 |
| 创建独立席位 | 创建了三个原生子任务，全部关闭父对话历史继承。平台曾同时报告两个执行席处于运行状态。 |
| 分发凭据 | 每个子任务只收到自己的 CAR 席位凭据，通过 CAR 领取任务。控制端凭据由管理会话保留。 |
| 子任务独立调用 CAR | 三席均自行领取并在首次提交时成功。盲评席只收到匿名材料，未见原席位身份或映射。 |
| 获取状态及原始结果 | 三席均返回完成结果。CAR 控制端回读到 A 席 7 + 5 = 12、B 席 9 + 8 = 17，以及两份匿名答案各得 1 分的评分原文。 |

验证边界。 这次实测证明了历史隔离、按席分发和 CAR 结果回读。凭据通过各自的任务载荷传递，平台日志的可见范围、跨席凭据拒绝，以及 CAR 回执与平台子任务身份的独立绑定仍未验证。CAR 接口声明支持锁分和解盲，本次按最小预检范围停在 SCORED，匿名映射仍未公开。

全程未调用主线 Dot、购买额外额度、使用付费 API 或绕过平台检查。

## Independent archival assessment
Arithmetic answers are correct. The report supports a candidate Work-managed CAR orchestration path, but does not establish formal cognitive independence, actual platform identity binding, credential isolation against cross-seat misuse, full protocol completion, independent quota pools, or resource savings. Raw CAR submissions, hashes, platform logs and controller credential were not supplied to the archiving session; no independent server verification is claimed. Exact model/effort telemetry and token consumption unavailable. Public experiment identifier redacted; original report remains in Owner conversation.

## Next experiment
E03-R2: reuse existing CAR and Work orchestration for four-arm cognitive/engineering asset comparison with fresh synthetic cases including READY and HOLD, independent deterministic verification, blind scoring, lock/reveal, resource and intervention measurements where available. Stop on safety blocks and preserve evidence; no bypass, paid API, main Dot invocation or unnecessary infrastructure rebuild. Model choice is an Owner decision; no cost superiority established.
