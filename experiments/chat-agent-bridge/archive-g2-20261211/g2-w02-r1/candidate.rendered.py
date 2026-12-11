from dataclasses import dataclass, replace
import re

MAX_TASKS = 16
MAX_REMEDIATIONS = 2
MAX_TOKEN = 128

STATES = frozenset({
    "proposed", "authorized", "queued",
    "dispatched", "awaiting_user_relay",
    "running", "result_received",
    "review_pending", "accepted",
    "remediation_pending", "blocked",
    "failed", "cancelled"
})

TERMINAL = frozenset({
    "accepted", "blocked", "failed", "cancelled"
})

INFLIGHT = frozenset({
    "dispatched", "awaiting_user_relay",
    "running", "review_pending"
})

ACTIONS = {
    "authorize": ("controller", {"proposed"}),
    "queue": ("controller", {"authorized"}),
    "dispatch": ("controller", {"queued"}),
    "relay": ("controller", {"dispatched"}),
    "start": ("observer", {
        "dispatched", "awaiting_user_relay"
    }),
    "result": ("worker", {
        "awaiting_user_relay", "running"
    }),
    "tool_failure": ("worker", {
        "awaiting_user_relay", "running"
    }),
    "review_open": ("controller", {"result_received"}),
    "approve": ("reviewer", {"review_pending"}),
    "reject": ("reviewer", {"review_pending"}),
    "revise": ("controller", {"remediation_pending"}),
    "block": ("controller", STATES - TERMINAL),
    "cancel": ("controller", STATES - TERMINAL),
    "revoke": ("controller", STATES - TERMINAL),
}

PROOF_REQUIRED = frozenset({
    "start", "result", "tool_failure",
    "approve", "reject"
})

CONTROL_STOP = frozenset({
    "cancel", "revoke", "block"
})

def token(value):
    return (
        type(value) is str
        and 0 < len(value) <= MAX_TOKEN
        and re.fullmatch(
            r"[A-Za-z0-9_.:-]+", value
        ) is not None
    )

@dataclass(frozen=True)
class Spec:
    task_id: str
    worker: str
    reviewer: str
    deps: tuple = ()

@dataclass(frozen=True)
class Principal:
    actor_id: str
    role: str

@dataclass(frozen=True)
class Event:
    event_id: str
    run_id: str
    task_id: str
    actor_id: str
    action: str
    expected_version: int
    candidate_version: int
    request_id: str = ""
    evidence_ref: str = ""
    subject_ref: str = ""

@dataclass(frozen=True)
class Proof:
    # 仅由可信验证入口注入。
    # 模型提交的 JSON 不得反序列化为可信 Proof。
    event: Event
    independently_verified: bool = False

@dataclass(frozen=True)
class Task:
    spec: Spec
    status: str = "proposed"
    version: int = 0
    candidate_version: int = 1
    authorized: bool = False
    revoked: bool = False
    remediations: int = 0

    worker_request: str = ""
    review_request: str = ""

    result_ref: str = ""
    review_ref: str = ""
    start_ref: str = ""

    # false 表示未取得启动证据，
    # 并非证明平台上的模型没有运行。
    model_started: bool = False
    backend: str = "unverified"
    cost_attribution: str = "unverified"

    stop_reason: str = ""

@dataclass(frozen=True)
class State:
    run_id: str
    tasks: tuple
    event_log: tuple = ()
    used_requests: tuple = ()
    recovery_hold: bool = False

def initialize(run_id, specs):
    if not token(run_id):
        raise ValueError("invalid_run_id")

    if type(specs) is not tuple:
        raise ValueError("invalid_specs")

    if not 1 <= len(specs) <= MAX_TASKS:
        raise ValueError("task_limit")

    index = {}

    for x in specs:
        if type(x) is not Spec:
            raise ValueError("invalid_spec")

        if not all(token(v) for v in (
            x.task_id, x.worker, x.reviewer
        )):
            raise ValueError("invalid_identity")

        if x.worker == x.reviewer:
            raise ValueError("self_review")

        if x.task_id in index:
            raise ValueError("duplicate_task")

        if (
            type(x.deps) is not tuple
            or len(x.deps) > MAX_TASKS
            or not all(token(d) for d in x.deps)
            or len(set(x.deps)) != len(x.deps)
        ):
            raise ValueError("invalid_dependencies")

        index[x.task_id] = x

    for x in specs:
        if any(d not in index for d in x.deps):
            raise ValueError("unknown_dependency")

    # Kahn：逐轮移除无未完成依赖的节点。
    unresolved = set(index)
    resolved = set()

    while unresolved:
        ready = {
            k for k in unresolved
            if set(index[k].deps) <= resolved
        }

        if not ready:
            raise ValueError("dependency_cycle")

        resolved.update(ready)
        unresolved.difference_update(ready)

    return State(
        run_id=run_id,
        tasks=tuple(
            Task(index[k]) for k in sorted(index)
        )
    )

def get_task(state, task_id):
    return next(
        (t for t in state.tasks
         if t.spec.task_id == task_id),
        None
    )

def dependencies_accepted(state, task):
    return all(
        get_task(state, d).status == "accepted"
        for d in task.spec.deps
    )

def valid_event(e):
    if type(e) is not Event:
        return False

    required = (
        e.event_id, e.run_id,
        e.task_id, e.actor_id, e.action
    )

    optional = (
        e.request_id,
        e.evidence_ref,
        e.subject_ref
    )

    return (
        all(token(x) for x in required)
        and all(x == "" or token(x) for x in optional)
        and type(e.expected_version) is int
        and 0 <= e.expected_version <= 128
        and type(e.candidate_version) is int
        and 1 <= e.candidate_version
        <= MAX_REMEDIATIONS + 1
    )

def next_actions(state, task_id):
    """
    只计算意图，不启动模型、不运行工具。
    返回 action -> tuple 或 HOLD 原因。
    """
    t = get_task(state, task_id)

    if t is None:
        return (), "unknown_task"

    if t.status in TERMINAL:
        return (), t.stop_reason or t.status

    if state.recovery_hold:
        return (), "uncertain_execution_reconcile"

    if t.revoked:
        return (), "authorization_revoked"

    if t.status == "proposed":
        return ("authorize",), ""

    if not t.authorized:
        return (), "authorization_missing"

    if t.status in {"authorized", "queued"}:
        if not dependencies_accepted(state, t):
            return (), "dependency_not_accepted"

    return {
        "authorized": (("queue",), ""),
        "queued": (("dispatch",), ""),
        "dispatched": (("relay", "start"), ""),
        "awaiting_user_relay": (
            ("start", "result", "tool_failure"), ""
        ),
        "running": (("result", "tool_failure"), ""),
        "result_received": (("review_open",), ""),
        "review_pending": (
            ("approve", "reject"), ""
        ),
        "remediation_pending": (
            ("revise",), ""
        ),
    }.get(t.status, ((), "no_allowed_action"))

def recover(state, *, external_uncertainty=True):
    """
    纯内存检查点恢复模型。
    未确认执行一律 HOLD，不生成重放意图。
    不提供自动解除 HOLD 的入口。
    """
    uncertain = (
        external_uncertainty is not False
        or any(
            t.status in INFLIGHT
            for t in state.tasks
        )
    )

    if state.recovery_hold or uncertain:
        return replace(state, recovery_hold=True)

    return state

def step(state, event, principal, proof=None):
    """
    纯确定性状态转换。

    principal 和 proof 必须来自可信外部入口，
    不能由待处理模型消息自行指定。

    成功：返回新的不可变 State。
    拒绝、HOLD、重复：返回原 State。

    调用方必须串行化提交，或使用原子 CAS。
    本函数不实现真实并发事务。
    """

    def reject(reason):
        return state, "REJECT:" + reason

    def hold(reason):
        return state, "HOLD:" + reason

    if not valid_event(event):
        return reject("schema")

    e = event

    if (
        type(principal) is not Principal
        or not token(principal.actor_id)
        or type(principal.role) is not str
        or e.actor_id != principal.actor_id
    ):
        return reject("identity")

    if e.run_id != state.run_id:
        return reject("run_mismatch")

    t = get_task(state, e.task_id)

    if t is None:
        return reject("unknown_task")

    if e.action not in ACTIONS:
        return reject("unknown_action")

    role, allowed_states = ACTIONS[e.action]

    if principal.role != role:
        return reject("role")

    if role == "worker":
        if principal.actor_id != t.spec.worker:
            return reject("worker_binding")

    if role == "reviewer":
        if (
            principal.actor_id != t.spec.reviewer
            or principal.actor_id == t.spec.worker
        ):
            return reject("reviewer_binding")

    # 幂等判定先于状态版本判定。
    # 只对已成功提交的事件保留记录。
    for old_event, old_principal in state.event_log:
        if old_event.event_id == e.event_id:
            if (
                old_event == e
                and old_principal == principal
            ):
                return state, "DUPLICATE"
            return reject("event_id_conflict")

    if e.expected_version != t.version:
        return reject("stale_state")

    if e.candidate_version != t.candidate_version:
        return reject("stale_candidate")

    if t.status not in allowed_states:
        return reject("illegal_transition")

    if (
        state.recovery_hold
        and e.action not in CONTROL_STOP
    ):
        return hold("uncertain_execution_reconcile")

    if e.action not in CONTROL_STOP | {"authorize"}:
        if not t.authorized or t.revoked:
            return reject("authorization")

    if e.action in {"queue", "dispatch"}:
        if not dependencies_accepted(state, t):
            return hold("dependency_not_accepted")

    # 约束字段形状：防止无关字段混入控制事件。
    if e.action not in (
        PROOF_REQUIRED | {"dispatch", "review_open"}
    ):
        if e.request_id:
            return reject("unexpected_request")

    if e.action not in PROOF_REQUIRED:
        if e.evidence_ref or e.subject_ref:
            return reject("unexpected_evidence")

    if e.action not in {"approve", "reject"}:
        if e.subject_ref:
            return reject("unexpected_subject")

    used = state.used_requests

    if e.action in {"dispatch", "review_open"}:
        if not token(e.request_id):
            return reject("missing_request")

        if e.request_id in used:
            return reject("request_reuse")

        used = used + (e.request_id,)

    if e.action in {
        "start", "result", "tool_failure"
    }:
        if (
            not t.worker_request
            or e.request_id != t.worker_request
        ):
            return reject("worker_request_mismatch")

    if e.action in {"approve", "reject"}:
        if (
            not t.review_request
            or e.request_id != t.review_request
        ):
            return reject("review_request_mismatch")

        if not t.result_ref:
            return hold("missing_result_evidence")

        if e.subject_ref != t.result_ref:
            return reject("review_subject_mismatch")

    if e.action in PROOF_REQUIRED:
        if not token(e.evidence_ref):
            return hold("missing_evidence")

        if (
            type(proof) is not Proof
            or proof.event != e
        ):
            return hold("unverified_evidence")

        if e.action in {"approve", "reject"}:
            if proof.independently_verified is not True:
                return hold("review_independence_unverified")

    a = e.action
    updates = {}

    if a == "authorize":
        updates = {
            "status": "authorized",
            "authorized": True
        }

    elif a == "queue":
        updates = {"status": "queued"}

    elif a == "dispatch":
        updates = {
            "status": "dispatched",
            "worker_request": e.request_id
        }

    elif a == "relay":
        updates = {"status": "awaiting_user_relay"}

    elif a == "start":
        updates = {
            "status": "running",
            "model_started": True,
            "start_ref": e.evidence_ref
        }

    elif a == "result":
        updates = {
            "status": "result_received",
            "result_ref": e.evidence_ref
        }

    elif a == "tool_failure":
        updates = {
            "status": "failed",
            "result_ref": e.evidence_ref,
            "stop_reason": "tool_failure"
        }

    elif a == "review_open":
        if not t.result_ref:
            return hold("missing_result_evidence")

        updates = {
            "status": "review_pending",
            "review_request": e.request_id
        }

    elif a == "approve":
        updates = {
            "status": "accepted",
            "review_ref": e.evidence_ref
        }

    elif a == "reject":
        if t.remediations >= MAX_REMEDIATIONS:
            updates = {
                "status": "failed",
                "review_ref": e.evidence_ref,
                "stop_reason": "remediation_limit"
            }
        else:
            updates = {
                "status": "remediation_pending",
                "review_ref": e.evidence_ref
            }

    elif a == "revise":
        if t.remediations >= MAX_REMEDIATIONS:
            return reject("remediation_limit")

        updates = {
            "status": "authorized",
            "candidate_version": t.candidate_version + 1,
            "remediations": t.remediations + 1,
            "worker_request": "",
            "review_request": "",
            "result_ref": "",
            "review_ref": "",
            "start_ref": "",
            "model_started": False,
            "backend": "unverified",
            "cost_attribution": "unverified"
        }

    elif a in CONTROL_STOP:
        updates = {
            "status": (
                "blocked" if a == "block"
                else "cancelled"
            ),
            "authorized": False,
            "revoked": a == "revoke" or t.revoked,
            "stop_reason": a
        }

    else:
        return reject("unimplemented_action")

    # 所有校验结束后才构造新状态。
    updated = replace(
        t,
        version=t.version + 1,
        **updates
    )

    new_state = replace(
        state,
        tasks=tuple(
            updated if x.spec.task_id == e.task_id
            else x
            for x in state.tasks
        ),
        event_log=state.event_log + ((e, principal),),
        used_requests=used
    )

    return new_state, "OK"
