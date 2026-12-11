from dataclasses import replace

C = Principal("controller-1", "controller")
W = Principal("worker-1", "worker")
R = Principal("reviewer-1", "reviewer")
O = Principal("observer-1", "observer")
W2 = Principal("worker-2", "worker")
R2 = Principal("reviewer-2", "reviewer")

def fresh(dependent=False):
    return initialize("run-1", (
        Spec("A", W.actor_id, R.actor_id),
        Spec(
            "B", W2.actor_id, R2.actor_id,
            ("A",) if dependent else ()
        )
    ))

def make_event(
    s, action, actor=C, task="A",
    request="", evidence="", subject="",
    **override
):
    t = get_task(s, task)

    values = {
        "event_id": f"{task}-{t.version}-{action}",
        "run_id": s.run_id,
        "task_id": task,
        "actor_id": actor.actor_id,
        "action": action,
        "expected_version": t.version,
        "candidate_version": t.candidate_version,
        "request_id": request,
        "evidence_ref": evidence,
        "subject_ref": subject
    }

    values.update(override)
    return Event(**values)

def ok(s, e, actor, expected, proof=None):
    previous = get_task(s, e.task_id)
    n, outcome = step(s, e, actor, proof)

    assert outcome == "OK", outcome
    assert n is not s

    current = get_task(n, e.task_id)

    assert current.status == expected
    assert current.version == previous.version + 1
    assert len(n.event_log) == len(s.event_log) + 1
    assert get_task(s, e.task_id) == previous

    for old in s.tasks:
        if old.spec.task_id != e.task_id:
            assert get_task(n, old.spec.task_id) == old

    return n

def unchanged(s, e, actor, expected, proof=None):
    n, outcome = step(s, e, actor, proof)

    assert outcome == expected, (outcome, expected)
    assert n is s
    assert n.tasks == s.tasks
    assert n.event_log == s.event_log
    assert n.used_requests == s.used_requests

def move(
    s, action, expected, actor=C,
    task="A", request="", evidence="",
    subject="", verified=False, independent=False
):
    e = make_event(
        s, action, actor, task,
        request, evidence, subject
    )

    p = Proof(e, independent) if verified else None

    return ok(s, e, actor, expected, p)

def queued(s, task="A"):
    if get_task(s, task).status == "proposed":
        s = move(s, "authorize", "authorized", task=task)

    return move(s, "queue", "queued", task=task)

def relayed(s):
    s = queued(s)
    rev = get_task(s, "A").candidate_version

    s = move(
        s, "dispatch", "dispatched",
        request=f"work-{rev}"
    )

    return move(s, "relay", "awaiting_user_relay")

def review_ready(s, with_start=False):
    s = relayed(s)
    rev = get_task(s, "A").candidate_version

    if with_start:
        s = move(
            s, "start", "running", O,
            request=f"work-{rev}",
            evidence=f"start-{rev}",
            verified=True
        )

    s = move(
        s, "result", "result_received", W,
        request=f"work-{rev}",
        evidence=f"result-{rev}",
        verified=True
    )

    return move(
        s, "review_open", "review_pending",
        request=f"review-{rev}"
    )

def review(s, action, expected):
    rev = get_task(s, "A").candidate_version

    return move(
        s, action, expected, R,
        request=f"review-{rev}",
        evidence=f"review-proof-{rev}",
        subject=f"result-{rev}",
        verified=True,
        independent=True
    )

# T01：正常完整流程
def T01():
    s = review_ready(fresh(), with_start=True)
    s = review(s, "approve", "accepted")

    t = get_task(s, "A")

    assert t.version == 8
    assert t.result_ref == "result-1"
    assert t.review_ref == "review-proof-1"
    assert t.model_started is True
    assert next_actions(s, "A")[0] == ()

# T02：未验收的前置任务
def T02():
    s = fresh(dependent=True)
    s = move(s, "authorize", "authorized", task="B")

    e = make_event(s, "queue", task="B")

    unchanged(
        s, e, C,
        "HOLD:dependency_not_accepted"
    )

    assert next_actions(s, "B") == (
        (), "dependency_not_accepted"
    )

    s = review(review_ready(s), "approve", "accepted")
    s = queued(s, "B")

    assert next_actions(s, "B") == (("dispatch",), "")

# T03：多个独立任务同时就绪
def T03():
    s = queued(queued(fresh(), "A"), "B")

    for task in ("A", "B"):
        assert next_actions(s, task) == (
            ("dispatch",), ""
        )
        assert get_task(s, task).model_started is False

    assert len(s.used_requests) == 0

    s = move(
        s, "dispatch", "dispatched",
        task="A", request="dispatch-A"
    )

    s = move(
        s, "dispatch", "dispatched",
        task="B", request="dispatch-B"
    )

    assert all(
        t.model_started is False for t in s.tasks
    )

# T04：循环依赖
def T04():
    original = fresh()

    invalid = (
        Spec("A", "w1", "r1", ("B",)),
        Spec("B", "w2", "r2", ("A",))
    )

    try:
        initialize("run-1", invalid)
    except ValueError as exc:
        assert str(exc) == "dependency_cycle"
    else:
        raise AssertionError("cycle accepted")

    assert original == fresh()

    try:
        initialize("run-1", (
            Spec("A", "w1", "r1", ("missing",)),
        ))
    except ValueError as exc:
        assert str(exc) == "unknown_dependency"
    else:
        raise AssertionError("unknown dependency accepted")

# T05：证据缺失
def T05():
    s = relayed(fresh())

    e = make_event(
        s, "result", W, request="work-1"
    )

    unchanged(s, e, W, "HOLD:missing_evidence")

    e = replace(e, evidence_ref="unverified-data")

    unchanged(s, e, W, "HOLD:unverified_evidence")

    s = move(
        s, "result", "result_received", W,
        request="work-1",
        evidence="result-1",
        verified=True
    )

    s = move(
        s, "review_open", "review_pending",
        request="review-1"
    )

    e = make_event(
        s, "approve", R,
        request="review-1",
        evidence="review-proof-1",
        subject="result-1"
    )

    unchanged(s, e, R, "HOLD:unverified_evidence")

    unchanged(
        s, e, R,
        "HOLD:review_independence_unverified",
        Proof(e, False)
    )

# T06：过期状态及旧候选回执
def T06():
    s = review_ready(fresh())

    old = make_event(
        s, "approve", R,
        request="review-1",
        evidence="old-review",
        subject="result-1"
    )

    s = review(s, "reject", "remediation_pending")
    s = move(s, "revise", "authorized")
    s = review_ready(s)

    unchanged(
        s, old, R, "REJECT:stale_state",
        Proof(old, True)
    )

    stale_candidate = replace(
        old,
        expected_version=get_task(s, "A").version
    )

    unchanged(
        s, stale_candidate, R,
        "REJECT:stale_candidate",
        Proof(stale_candidate, True)
    )

    wrong_subject = make_event(
        s, "approve", R,
        request="review-2",
        evidence="new-proof",
        subject="result-1"
    )

    unchanged(
        s, wrong_subject, R,
        "REJECT:review_subject_mismatch",
        Proof(wrong_subject, True)
    )

# T07：重复、冲突及乱序事件
def T07():
    s = queued(fresh())

    e = make_event(
        s, "dispatch", request="work-1"
    )

    s = ok(s, e, C, "dispatched")
    s = move(s, "relay", "awaiting_user_relay")

    unchanged(s, e, C, "DUPLICATE")

    conflict = replace(e, request_id="changed")

    unchanged(
        s, conflict, C,
        "REJECT:event_id_conflict"
    )

    premature = make_event(
        s, "approve", R,
        request="review-1",
        evidence="review-proof-1",
        subject="result-1"
    )

    unchanged(
        s, premature, R,
        "REJECT:illegal_transition",
        Proof(premature, True)
    )

# T08：同版本竞争提交
# 这里只验证串行提交语义，不测试真实线程。
def T08():
    s = move(fresh(), "authorize", "authorized")

    q = make_event(s, "queue")
    c = make_event(s, "cancel")

    first = ok(s, q, C, "queued")
    unchanged(first, c, C, "REJECT:stale_state")

    second = ok(s, c, C, "cancelled")
    unchanged(second, q, C, "REJECT:stale_state")

# T09：取消、撤销及非法复活
def T09():
    s = queued(fresh())
    s = move(s, "revoke", "cancelled")

    assert get_task(s, "A").revoked is True

    e = make_event(
        s, "dispatch", request="forbidden"
    )

    unchanged(
        s, e, C, "REJECT:illegal_transition"
    )

    e = make_event(s, "authorize")

    unchanged(
        s, e, C, "REJECT:illegal_transition"
    )

    s = relayed(fresh())

    pending = make_event(
        s, "result", W,
        request="work-1", evidence="late-result"
    )

    s = move(s, "cancel", "cancelled")

    unchanged(
        s, pending, W, "REJECT:stale_state",
        Proof(pending)
    )

    assert next_actions(s, "A")[0] == ()

# T10：独立复审拒绝
def T10():
    s = review_ready(fresh())
    s = review(s, "reject", "remediation_pending")

    assert get_task(s, "A").status != "accepted"

    s = move(s, "revise", "authorized")
    t = get_task(s, "A")

    assert t.candidate_version == 2
    assert t.remediations == 1
    assert t.worker_request == ""
    assert t.review_request == ""
    assert t.result_ref == ""
    assert t.review_ref == ""
    assert t.model_started is False

# T11：整改次数耗尽
def T11():
    s = fresh()

    # 独立 oracle：初版加两次整改，
    # 第三次拒绝必须停止。
    for expected_revision in (1, 2, 3):
        s = review_ready(s)

        assert (
            get_task(s, "A").candidate_version
            == expected_revision
        )

        expected = (
            "failed" if expected_revision == 3
            else "remediation_pending"
        )

        s = review(s, "reject", expected)

        if expected_revision != 3:
            s = move(s, "revise", "authorized")

    t = get_task(s, "A")

    assert t.remediations == 2
    assert t.stop_reason == "remediation_limit"

    e = make_event(s, "revise")

    unchanged(
        s, e, C, "REJECT:illegal_transition"
    )

# T12：伪造身份、自审、跨任务证据混配
def T12():
    s = review_ready(fresh())

    e = make_event(
        s, "approve", R,
        request="review-1",
        evidence="review-proof",
        subject="result-1"
    )

    unchanged(
        s, e, W, "REJECT:identity",
        Proof(e, True)
    )

    fake_reviewer = Principal(
        W.actor_id, "reviewer"
    )

    impersonated = replace(
        e, actor_id=W.actor_id
    )

    unchanged(
        s, impersonated, fake_reviewer,
        "REJECT:reviewer_binding",
        Proof(impersonated, True)
    )

    foreign = replace(e, task_id="B")

    unchanged(
        s, e, R, "HOLD:unverified_evidence",
        Proof(foreign, True)
    )

    wrong_run = replace(e, run_id="run-2")

    unchanged(
        s, wrong_run, R, "REJECT:run_mismatch",
        Proof(wrong_run, True)
    )

    wrong_request = replace(
        e, request_id="foreign-request"
    )

    unchanged(
        s, wrong_request, R,
        "REJECT:review_request_mismatch",
        Proof(wrong_request, True)
    )

    try:
        initialize("run-1", (
            Spec("X", "same", "same"),
        ))
    except ValueError as exc:
        assert str(exc) == "self_review"
    else:
        raise AssertionError("self-review accepted")

# T13：派发及中转不代表模型启动
def T13():
    s = queued(fresh())

    s = move(
        s, "dispatch", "dispatched",
        request="work-1"
    )

    assert get_task(s, "A").model_started is False

    s = move(s, "relay", "awaiting_user_relay")

    assert get_task(s, "A").model_started is False

    e = make_event(
        s, "start", O,
        request="work-1",
        evidence="alleged-start"
    )

    unchanged(
        s, e, O, "HOLD:unverified_evidence"
    )

    s = move(
        s, "result", "result_received", W,
        request="work-1", evidence="result-1",
        verified=True
    )

    # 接收结果不得反向捏造独立启动事件。
    assert get_task(s, "A").model_started is False

# T14：未知后端及费用归属
def T14():
    s = review_ready(fresh(), with_start=True)
    s = review(s, "approve", "accepted")

    t = get_task(s, "A")

    assert t.backend == "unverified"
    assert t.cost_attribution == "unverified"

# T15：不确定检查点恢复
def T15():
    s = relayed(fresh())
    restored = recover(s)

    assert restored.recovery_hold is True

    assert next_actions(restored, "A") == (
        (), "uncertain_execution_reconcile"
    )

    e = make_event(
        restored, "result", W,
        request="work-1", evidence="result-1"
    )

    unchanged(
        restored, e, W,
        "HOLD:uncertain_execution_reconcile",
        Proof(e)
    )

    assert restored.used_requests == s.used_requests
    assert restored.event_log == s.event_log

    # 即使外部声称没有额外不确定性，
    # 未确认的在途任务仍不得重放。
    assert recover(
        s, external_uncertainty=False
    ).recovery_hold is True

    clean = queued(fresh())

    assert recover(
        clean, external_uncertainty=False
    ) is clean

# T16：任务数量和输入规模限制
def T16():
    original = fresh()

    too_many = tuple(
        Spec(f"T{i}", "w", "r")
        for i in range(17)
    )

    try:
        initialize("run-1", too_many)
    except ValueError as exc:
        assert str(exc) == "task_limit"
    else:
        raise AssertionError("task limit exceeded")

    e = make_event(
        original, "authorize",
        event_id="X" * 129
    )

    unchanged(
        original, e, C, "REJECT:schema"
    )

    assert original == fresh()

TESTS = (
    T01, T02, T03, T04,
    T05, T06, T07, T08,
    T09, T10, T11, T12,
    T13, T14, T15, T16
)

def run_suite():
    # 仅在获得明确的测试执行授权后调用。
    results = {}

    for test in TESTS:
        try:
            test()
        except Exception as exc:
            results[test.__name__] = {
                "status": "failed",
                "error": type(exc).__name__,
                "detail": str(exc)
            }
        else:
            results[test.__name__] = {
                "status": "passed"
            }

    return {
        "evidence_class": "synthetic_in_memory",
        "total": len(TESTS),
        "passed": sum(
            r["status"] == "passed"
            for r in results.values()
        ),
        "failed": sum(
            r["status"] == "failed"
            for r in results.values()
        ),
        "results": results,
        "real_platform_qualification": False,
        "formal_acceptance": False
    }
