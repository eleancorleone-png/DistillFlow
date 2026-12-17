"""Independent fixed-fixture witness for the opt-in installed 043 mode.

Browser controls and fresh launcher reads are uninstrumented. The separate
installed native child has a witness-only hard-exit point and a fail-on-legacy
call tripwire; neither modifies the installed package or claims OS telemetry.
"""
from copy import deepcopy
import ctypes
import os
from pathlib import Path
import subprocess
import sys

# Python isolated mode does not add the script directory; only siblings copied
# by the existing ordinary-user harness are needed in the standalone child.
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
import check_personal_cloud_half_transaction as fixed
import check_personal_cloud_workspace_half as browser
if __name__ == "__main__":
    sys.path.pop(0)

MODE = "PINNED_INTEGER_DATA"
REASON = "PINNED_DATA_POLICY_PASS"
PROFILE = ("distillflow/pure-integer-data/1",
           "ascii/no-comments; module/function/return; exact-int; decimal",
           "positional-name; unary +/-; binary +,-,*,// (floor; zero rejected)",
           (1024, 4, 32, 20, 64, 64, 16, 16))
CASES = [[[4], 2], [[5], 3]]
PROFILE_PIN = fixed.sha(PROFILE)


def fixture_pin(label, source):
    record = [label, PROFILE, fixed.pin(source), "half", ["n"], CASES]
    return fixed.pin(b"distillflow/pure-integer-data/fixture/1\x00" + fixed.wire(record))


LEFT = fixture_pin("half-original", fixed.ORIGINAL)
RIGHT = fixture_pin("half-candidate", fixed.CHANGED)
POLICY = fixed.sha([MODE, PROFILE_PIN, "half", ["n"], CASES, LEFT, RIGHT])
BOUND = dict(mode=MODE, profile_sha256=PROFILE_PIN, policy_sha256=POLICY,
             baseline_fixture_sha256=LEFT, candidate_fixture_sha256=RIGHT)


def bind(old):
    expected = dict(old, pinned_data=BOUND)
    pin = fixed.sha(expected)
    return (expected, pin, fixed.sha(["apply-isolated", pin]),
            fixed.sha(["test-before-and-after", pin]))


def expected_arm(baseline):
    seen = [2, 2] if baseline else [2, 3]
    matches = [True, not baseline]
    rows = [dict(position=i, args=args, expected=expected, observed=observed,
                 status="matched" if passed else "mismatch", passed=passed)
            for i, ((args, expected), observed, passed) in enumerate(zip(CASES, seen, matches))]
    return dict(status="FAIL" if baseline else "PASS", policy_sha256=POLICY,
                source_sha256=fixed.pin(fixed.ORIGINAL if baseline else fixed.CHANGED),
                case_count=2, passed=sum(matches), failed=2-sum(matches), results=rows,
                mode=MODE, role="baseline" if baseline else "candidate",
                profile_sha256=PROFILE_PIN, fixture_sha256=LEFT if baseline else RIGHT)


def status(launcher, cwd, args, expected, action="fixture-status"):
    before = fixed.snapshot(cwd)
    proc = fixed.run(launcher, cwd, action, *args)
    row = fixed.exact_json(proc.stdout)
    fixed.need(proc.returncode == (0 if expected == "VERIFIED" else 2)
               and row.get("status") == expected and not proc.stderr, "PINNED_FRESH_READ")
    fixed.need(before == fixed.snapshot(cwd), "PINNED_READ_WROTE_FILES")
    return row


def browser_result(ui, launcher, home, expected, intent, evidence):
    sandbox = home / "transactions"
    txid = expected["transaction_id"]
    folder = sandbox / ("tx-" + txid)
    ui.need(list(sandbox.iterdir()) == [folder] and folder.resolve(strict=True) == folder
            and (folder / "work.py").read_bytes() == fixed.CHANGED
            and (folder / "before.bin").read_bytes() == fixed.ORIGINAL, "PINNED_DELIVERY")
    journal = (folder / "state.json").read_bytes()
    order = expected_arm(True), expected_arm(False)
    wanted = dict(phase="VERIFIED", reason=REASON, intent=expected,
                  baseline=order[0], result=order[1], restored=False)
    ui.need(fixed.wire(ui.exact(journal)) == fixed.wire([wanted, fixed.sha(wanted)]),
            "PINNED_JOURNAL")
    args = ("--root", sandbox, "--transaction-id", txid, "--intent-sha256", intent)
    row = status(launcher, home, args, "VERIFIED")
    terminal = dict(transaction_id=txid, intent_sha256=intent, status="VERIFIED",
                    reason=REASON, restored=False, release=False,
                    baseline=order[0], result=order[1], delivery=str(folder / "work.py"))
    ui.need(fixed.wire(row) == fixed.wire(terminal), "PINNED_BROWSER_VS_FRESH_READ")
    evidence.update(intent_sha256=intent, journal_sha256=fixed.pin(journal),
                    policy=BOUND, baseline=order[0], candidate=order[1],
                    read_only_installed_status=True, release=False)
    # All mutations below involve only a detached copy in this disposable
    # synthetic test. A new process rejects semantically invalid retained data
    # even with a fresh well-formed checksum and, for the mode pin, fresh ID.
    path = folder / "state.json"
    answers = {}
    mutations = ("ordered_rows", "profile_pin")
    try:
        for kind in mutations:
            changed = deepcopy(wanted)
            if kind == "ordered_rows":
                changed["result"]["results"].reverse()
            else:
                changed["intent"]["pinned_data"]["profile_sha256"] = fixed.wrong(PROFILE_PIN)
            path.write_bytes(fixed.wire([changed, fixed.sha(changed)]))
            probe = (*args[:-1], fixed.sha(changed["intent"]))
            denied = status(launcher, home, probe, "HOLD")
            ui.need(denied["release"] is False and not denied.get("delivery"),
                    "PINNED_RETAINED_MALFORMED_RELEASE")
            answers[kind] = "HOLD"
    finally:
        path.write_bytes(journal)
    evidence["cold_retained_rejections"] = answers
    return order


def native_inputs(root, txid):
    project, sandbox = root / "source", root / "tx"
    return dict(root=sandbox, transaction_id=txid, source_root=project, source=project / fixed.TARGET,
                target=fixed.TARGET, symbol=fixed.SYMBOL, source_sha256=fixed.pin(fixed.ORIGINAL),
                proposal=proposal(), candidate=fixed.CHANGED, policy=fixed.POLICY,
                scope=fixed.PROFILE + ":" + fixed.pin(b"043 independent native fault witness"),
                fixture=True, pinned_data=True)


def proposal():
    fixture_sha, _, _ = fixed.fixture_pins()
    return fixed.wire(dict(profile=fixed.PROFILE, status="SYNTHETIC_FIXTURE",
                           decision="FIXED_PUBLIC_FIXTURE", fixture_sha256=fixture_sha,
                           target=fixed.TARGET, symbol=fixed.SYMBOL, diff=fixed.DIFF,
                           source_sha256=fixed.pin(fixed.ORIGINAL),
                           proposed_sha256=fixed.pin(fixed.CHANGED),
                           proposed_utf8=fixed.CHANGED.decode("ascii")))


def independently_pin(args):
    _, proposal_pin, policy = fixed.fixture_pins()
    old = dict(profile=fixed.TX_PROFILE, root=str(args["root"]), transaction_id=args["transaction_id"],
               scope=args["scope"], source_root=str(args["source_root"]), source=str(args["source"]),
               target=fixed.TARGET, symbol=fixed.SYMBOL, source_sha256=fixed.pin(fixed.ORIGINAL),
               proposal_sha256=proposal_pin, candidate_sha256=fixed.pin(fixed.CHANGED),
               policy_sha256=policy, case_count=2, release=False, fixture_profile=fixed.PROFILE)
    return old, bind(old)


def child(stage, root):
    fixed.need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
               and sys.platform == "win32" and not ctypes.windll.shell32.IsUserAnAdmin(),
               "PINNED_NATIVE_NOT_ORDINARY")
    stage, root = (Path(x).resolve(strict=True) for x in (stage, root))
    tx, policy_module, _ = fixed.installed_modules(stage)

    def forbidden_worker(*args, **kwargs):
        # Non-catchable by the transaction; explicit unexpected exit-code.
        os._exit(75)
    tx.run_policy = policy_module.run_policy = forbidden_worker

    def bad_approval(label, **override):
        inputs = native_inputs(root, label)
        old, (_, new_intent, apply, test) = independently_pin(inputs)
        source, sandbox = inputs["source"], inputs["root"]
        before = fixed.snapshot(root)
        if "source_mutation" in override:
            original = source.read_bytes()
            source.write_bytes(b"def half(n):\n    return n // 3\n")
            snapshot = fixed.snapshot(root)
            try:
                try:
                    tx.execute(**inputs, approve_apply=apply, approve_test=test)
                except ValueError:
                    pass
                else:
                    raise RuntimeError("PINNED_SOURCE_PIN_NOT_REJECTED")
                fixed.need(snapshot == fixed.snapshot(root), "PINNED_PIN_REFUSAL_WRITES")
            finally:
                source.write_bytes(original)
            return
        if override.get("old"):
            old_intent = fixed.sha(old)
            fixed.need(new_intent != old_intent, "PINNED_MODE_NOT_IN_INTENT")
            apply, test = fixed.sha(["apply-isolated", old_intent]), fixed.sha(["test-before-and-after", old_intent])
        if override.get("swapped"):
            apply, test = test, apply
        if override.get("other_scope"):
            foreign = dict(inputs, scope=fixed.PROFILE + ":" + fixed.pin(b"043 separate public session"))
            _, (_, foreign_intent, apply, test) = independently_pin(foreign)
            fixed.need(new_intent != foreign_intent, "PINNED_SCOPE_NOT_IN_INTENT")
        if override.get("candidate_mutation"):
            inputs["candidate"] = b"def half(n):\n    return (n + 2) // 2\n"
        approvals = {"approve_apply": apply, "approve_test": test}
        if override.get("missing"):
            del approvals[override["missing"]]
        try:
            tx.execute(**inputs, **approvals)
        except (TypeError, ValueError):
            pass
        else:
            raise RuntimeError("PINNED_NEGATIVE_ACCEPTED_" + label)
        fixed.need(before == fixed.snapshot(root) and not list(sandbox.iterdir()),
                   "PINNED_NEGATIVE_WROTE_" + label)

    bad_approval("missing-apply", missing="approve_apply")
    bad_approval("missing-test", missing="approve_test")
    bad_approval("swapped", swapped=True)
    bad_approval("old-mode", old=True)
    bad_approval("other-scope", other_scope=True)
    bad_approval("candidate-pin", candidate_mutation=True)
    bad_approval("source-pin", source_mutation=True)

    normal = native_inputs(root, "native-positive")
    _, (expected, intent, apply, test) = independently_pin(normal)
    plan = tx.preview(**normal)
    fixed.need(plan == dict(intent=expected, intent_sha256=intent, apply_sha256=apply, test_sha256=test),
               "PINNED_NATIVE_PLAN")
    answer = tx.execute(**normal, approve_apply=apply, approve_test=test)
    fixed.need(answer["status"] == "VERIFIED" and answer["reason"] == REASON
               and answer["release"] is False and fixed.wire(answer["baseline"]) == fixed.wire(expected_arm(True))
               and fixed.wire(answer["result"]) == fixed.wire(expected_arm(False)),
               "PINNED_NATIVE_TRIPWIRE_POSITIVE")

    crash = native_inputs(root, "native-crash")
    _, (_, _, apply, test) = independently_pin(crash)
    persist = tx._persist

    def stop_after_write(folder, name, data, **kwargs):
        result = persist(folder, name, data, **kwargs)
        if name == "work.py" and data == fixed.CHANGED:
            current = fixed.exact_json((folder / "state.json").read_bytes())
            fixed.need((folder / name).read_bytes() == fixed.CHANGED
                       and (folder / "before.bin").read_bytes() == fixed.ORIGINAL
                       and current[0]["phase"] == "APPLYING" and current[0]["result"] is None,
                       "PINNED_CRASH_POINT_NOT_AFTER_NATIVE_WRITE")
            os._exit(74)
        return result
    tx._persist = stop_after_write
    tx.execute(**crash, approve_apply=apply, approve_test=test)
    raise RuntimeError("PINNED_HARD_EXIT_NOT_REACHED")


def native(stage, root):
    root.mkdir()
    (root / "source").mkdir()
    (root / "tx").mkdir()
    source = root / "source"
    (source / fixed.TARGET).write_bytes(fixed.ORIGINAL)
    (source / "not-selected.txt").write_bytes(b"unchanged public sibling\n")
    env = {k:v for k, v in os.environ.items() if k.upper() in fixed.RUNTIME}
    proc = subprocess.run([sys.executable,"-I","-B","-S",str(Path(__file__).resolve(strict=True)),
                           "--hard-exit",str(stage),str(root)], cwd=root, env=env,
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=65, check=False)
    fixed.need(proc.returncode == 74 and not proc.stdout and not proc.stderr,
               "PINNED_NATIVE_HARD_EXIT_NOT_WITNESSED")
    launcher = stage / "preview/launch.py"
    normal, crash = [native_inputs(root, name) for name in ("native-positive", "native-crash")]
    _, (_, normal_pin, _, _) = independently_pin(normal)
    _, (crash_intent, crash_pin, _, _) = independently_pin(crash)
    ok_args = ("--root", root / "tx", "--transaction-id", "native-positive", "--intent-sha256", normal_pin)
    row = status(launcher, root, ok_args, "VERIFIED")
    fixed.need(row["reason"] == REASON and row["release"] is False, "PINNED_NATIVE_POSITIVE_STATUS")
    folder = root / "tx/tx-native-crash"
    j = fixed.exact_json((folder / "state.json").read_bytes())
    fixed.need(j[1] == fixed.sha(j[0]) and fixed.wire(j[0]["intent"]) == fixed.wire(crash_intent)
               and j[0]["phase"] == "APPLYING" and j[0]["result"] is None
               and (folder / "work.py").read_bytes() == fixed.CHANGED
               and (folder / "before.bin").read_bytes() == fixed.ORIGINAL,
               "PINNED_PRETERMINAL_AFTER_HARD_EXIT")
    args = ("--root", root / "tx", "--transaction-id", "native-crash", "--intent-sha256", crash_pin)
    cold = status(launcher, root, args, "IN_PROGRESS")
    original = fixed.snapshot(source)
    proc = fixed.run(launcher, root, "fixture-recover", *args)
    recovered = fixed.exact_json(proc.stdout)
    fixed.need(proc.returncode == 2 and recovered.get("status") == "HOLD"
               and not proc.stderr and recovered["reason"] == "INTERRUPTED_APPLYING"
               and recovered["restored"] is True and cold["release"] is False
               and recovered["release"] is False and not recovered.get("delivery")
               and (folder / "work.py").read_bytes() == fixed.ORIGINAL
               and original == fixed.snapshot(source)
               and (source / fixed.TARGET).read_bytes() == fixed.ORIGINAL
               and (source / "not-selected.txt").read_bytes() == b"unchanged public sibling\n",
               "PINNED_RECOVERY_BYTES_OR_SCOPE")
    reread = status(launcher, root, args, "HOLD")
    fixed.need(fixed.wire(reread) == fixed.wire(recovered), "PINNED_RECOVERY_COLD_DRIFT")
    return dict(instrumentation="installed_native_child_fixed_fixture_fail_on_legacy_call",
                policy=BOUND, approvals_and_pin_negatives=["missing_apply","missing_test",
                    "swapped","old_mode","different_synthetic_scope","candidate_pin","source_pin"], hard_exit_code=74,
                preterminal="APPLYING", after_new_process_recovery="HOLD_RESTORED",
                no_write_from_cold_reads=True, release=False)


def http_missing_approval(ui, launcher, cwd, modules):
    with ui.workspace(launcher, cwd, half=True, pinned_data=True) as (child, url, code):
        (home,) = cwd.glob("df24-*")
        _, pair = ui.fetch_markup(url, "/pair", 200, {"code":code})
        _, prepared = ui.fetch_markup(url, "/approve", 200, {"nonce":pair.nonces["/approve"]})
        browser._prepared(ui, home, modules)
        frozen = ui.stamp(home / "source"), ui.stamp(home / "work")
        _, plan = ui.fetch_markup(url, "/preview", 200, {"nonce":prepared.nonces["/preview"]})
        # This negative uses a real in-session valid action nonce with no
        # corresponding confirmation. No browser script or synthetic dispatch.
        body, end = ui.fetch_markup(url, "/apply", 403, {"nonce":plan.nonces["/apply"]})
        ui.need(b"HOLD" in body and not end.forms, "PINNED_NO_BROWSER_CONFIRMATION")
        # A missing field is rejected by HTTP length validation before the
        # panel consumes its nonce. Stop explicitly without applying.
        browser._empty(ui, home)
        stop, tail = ui.fetch_markup(url, "/stop", 200, {"nonce":plan.nonces["/stop"]})
        ui.need(not tail.forms, "PINNED_MISSING_FIELD_STOP")
        ui.closed(child, url, 0)
        browser._empty(ui, home)
        ui.need(frozen == (ui.stamp(home / "source"), ui.stamp(home / "work")), "PINNED_NO_APPROVAL_DRIFT")


def verify(ui, driver, installed, under, modules, report):
    out = report["pinned_data"] = dict(status="HOLD")
    canceled = browser._visit(ui, driver, installed/"preview/launch.py", under/"P43",
                              modules, report, cancel=True, bounded=sys.modules[__name__])
    frozen = ui.stamp(under/"P43")
    completed = browser._visit(ui, driver, installed/"preview/launch.py", under/"R43",
                               modules, report, cancel=False, bounded=sys.modules[__name__])
    ui.need(canceled != completed and ui.stamp(under/"P43") == frozen, "PINNED_SESSION_SEPARATION")
    report["phase"] = "PINNED_HTTP_MISSING"
    http_missing_approval(ui, installed/"preview/launch.py", under/"G43", modules)
    out["missing_browser_confirmation_rejected"] = True
    report["phase"] = "PINNED_NATIVE"
    out["native"] = native(installed, under/"N43")
    out.update(status="INSTALLED_PINNED_DATA_PASS", original_and_neighbor_unchanged=True,
               process_telemetry="not_measured", formal_acceptance=False)


if __name__ == "__main__":
    fixed.need(len(sys.argv) == 4 and sys.argv[1] == "--hard-exit", "PINNED_CHILD_ARGS")
    child(*sys.argv[2:])
