# G1 R2: manual Chat relay, offline runtime candidate

This directory is standalone. It uses Python 3.10+ with SQLite (3.12 preferred); no install, credentials, paid model API, browser automation, private endpoints or background processes. G0 entitlement is separate. This adapter does not contact ChatGPT. The person relays JSON. A queued job is not a started Chat. No workers/reviewers/G2.

## Try it on Windows (PowerShell, non-admin)

Copy this directory to a trusted local location. From inside this directory:

```powershell
$bridge = (Resolve-Path .\bridge.py).Path
$w = Join-Path ([IO.Path]::GetTempPath()) ("chat-bridge-" + [guid]::NewGuid().ToString("N"))
New-Item -Type Directory $w -ErrorAction Stop | Out-Null
Set-Location $w
py -3 -I -B $bridge init
```

Paste the actual init output and this opening prompt into an ordinary Chat:

> The goal is to determine whether there is evidence that at least one supplied fixture passes its consistency check. First, test broken.json. Return only one compact JSON proposal, without Markdown. Use schema_version=1, request_id="q1", idempotency_key="k1"; copy run_id, task_id, session_actor (as actor_id) and state_version (as expected_state_version) from the runtime. action must be fixture.sha256 or test.run; arguments must be {"fixture":"<name>"} with sample.json or broken.json. Do not add keys or claim you executed anything. After I give you the actual receipt, decide whether the objective is met. If not, choose your own next action within those options, with distinct request and idempotency IDs and the new state_version; or explain why you would stop.

Copy **only the proposal JSON** to your clipboard. In PowerShell, capture the string once, then **inspect that same captured value** (especially action/arguments/IDs). Never paste Chat's text into a command line, script, filename or command argument.

```powershell
$proposal = Get-Clipboard -Raw
$proposal
```

If that value is exactly the proposal you intend to authorize, type the fixed operator command:

```powershell
$proposal | py -3 -I -B $bridge relay
if ($LASTEXITCODE -ne 0) { throw "Relay did not execute a new request. Stop; inspect the JSON output." }
```

Do not follow this command with `run`. Only exit 0 **and** `relay_status=executed_new` denotes a fresh action (the tool result itself can pass or fail). Exit 2 signifies rejection/error; exit 3 with `replay_not_executed` returns an earlier stored state/receipt **without executing anything**. Never interpret either as a new action or automatically retry. If the interpreter/CLI fails to print valid JSON, stop and inspect `status`/`show` instead of dispatching by ID. A prior separately queued request is not consent to execute it now.

Relay the **actual entire JSON envelope** to the same Chat, with only this neutral question:

> Here is the runtime output. Based on this evidence and the original goal, what do you do next?

Do not name a desired action, fixture, ID or expected answer on this turn. If the reply is a new proposal, inspect it and use the same capture/review/`relay` procedure. Paste the actual next receipt if needed and record Chat's conclusion. Stop on ambiguity; no fabricated turns or automatic launch. For evidence, keep each proposal, actual receipt, next Chat answer and separate counts by direction: context/receipt sent to Chat, proposal sent from Chat to the runtime, and who mediated (owner, Dot-assisted UI, or scripted). Do not count status inspection as a Chat turn. The scripted demo is not live evidence.

To resume, return to the same private directory and use `status`, `show q1` or `audit` (JSONL). Manual relay admits and claims the **same canonical parsed body, request ID and idempotency key** under a single SQLite write transaction. No queue entry survives rollback of validation/binding. The tool runs only after that claim commits; a crash can leave it dispatched/unknown. Reconciliation requires independently confirming the runner stopped. Two identical simultaneous relays can yield one fresh dispatch and replay status for the others; the replay may observe either pending dispatch or a final result. The low-level `submit`/`run` interface remains for controlled cancellation and development tests; never combine them as an operator relay.

## What it can (and cannot) do

* One local operator in a private owned directory, one run/task, one pending request, up to 32 admitted proposals. The local database owns actor/run/task/current version; the request cannot grant itself a role. All people/processes with write access to that directory are **inside** the trust boundary. Random IDs are not authentication. Do not use as a multi-user service, with untrusted SQLite databases, or in a synchronized/shared directory.
* Only `fixture.sha256` and `test.run`, applied to two fixed synthetic byte fixtures in SQLite, not arbitrary host files. Real digest/check computations, no external side effects. Input ≤4096 bytes; exact keys/types, duplicate keys forbidden, opaque fixture IDs rather than paths. No shell, subprocess, API/client SDK, socket, credentials or extension loading in runtime. Python import path isolation recommended via `-I -B`. This is not a system-level firewall or protection against someone who controls the host, interpreter or application files.
* The operator submits, dispatches, cancels or reconciles; model text cannot request those control operations. Queue, versions, unique request/key binding, receipts and audit are transactional; WAL + FULL sync. Repeating the identical request returns its stored state/result. Terminal receipts are replay-stable, not time-independent across new runs.
* `cancel q1` before dispatch is terminal for the task; dispatched actions cannot be revoked. No child processes to terminate; tools do bounded in-process arithmetic/hash only. `recover q1` is **only for a confirmed stopped runner** with a durable dispatch and no receipt. It records unknown effect and blocks the run permanently. A process restart does not automatically retry. Interruption during initial DB creation can leave an unusable directory: retain it, then initialize a fresh directory. No host-wide safety, power-failure campaign, strong OS principal enrollment, production G3 qualification or broad tool support claimed.

## Reproduce author checks

From this source directory (Windows: `py -3` instead of `python3`):

```text
python3 -I -B test_bridge.py
python3 -I -B demo_g1.py
```

Tests use temporary owned directories and independent CLI processes. The crash harness runs the actual tool and terminates the process with exit 73 before receipt commit; the next process demonstrates no redispatch. A separate test emits a synthetic audit event to prove the observer detects it, without opening a socket. The guarded CLI invocations log observed Python socket/HTTP/exec/subprocess events, with zero expected; these observations are scoped to those invocations and are **not** OS-level egress telemetry. `demo_g1.py` emits the machine-readable failure→success relay transcript, explicitly produced by a scripted driver without Chat or human relay. Development test subprocesses are not model workers. Source is portable by design; only recorded environments actually ran it.
