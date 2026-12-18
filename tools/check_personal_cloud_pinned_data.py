"""Independent fixed-fixture witness for the opt-in installed 043 mode.

Browser controls and fresh launcher reads are uninstrumented. The separate
installed native child has a witness-only hard-exit point and a fail-on-legacy
call tripwire; neither modifies the installed package or claims OS telemetry.
"""
from copy import deepcopy
import ctypes
import os
import re
import stat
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



NEW_SCHEMA_064 = "DF.PUBLIC.HALF.PINNED.RESULT/1"
LEAF_064 = "task-result.json"
SELECTOR_064 = "form[action='/retain-result'] input[name=nonce]"
STATUS_064 = "INSTALLED_PINNED_RESULT_KEEP_PASS_064"


def _one_reader_064(launcher, cwd, saved, raw, left, right):
    """Real installed reader only, with exact bytes isolated from the producer."""
    cwd.mkdir(mode=0o700)
    path = cwd / LEAF_064
    with path.open("xb") as stream:
        stream.write(raw)
    pin = fixed.pin(raw)
    doc = fixed.exact_json(raw)
    fixed.need(doc["schema"] == NEW_SCHEMA_064 and doc["baseline"] == left
               and doc["candidate"] == right and left["role"] == "baseline"
               and right["role"] == "candidate", "KEEP_064_BOUND_ACTUAL_ROWS")
    local = fixed.snapshot(cwd)
    args = ("task-result-review", "--file", path, "--sha256", pin)
    proc = fixed.run(launcher, cwd, *args)
    out = fixed.report(proc, "TASK_RESULT_REVIEW", "KEEP_064_READER")
    fixed.need(not proc.stderr and out == dict(status="TASK_RESULT_REVIEW", sha256=pin,
               pin="MATCH", origin="UNVERIFIED", authorized_dispatch=False, release=False,
               result=doc) and fixed.snapshot(cwd) == local, "KEEP_064_READER_DRIFT")

    def refused(*arguments):
        result = fixed.run(launcher, cwd, "task-result-review", "--file", *arguments)
        fixed.need(result.returncode == 2 and not result.stdout and fixed.exact_json(result.stderr)
                   == dict(status="HOLD", authorized_dispatch=False, release=False),
                   "KEEP_064_EXPECTED_READER_DENIAL")

    refused(path)
    refused(path, "--sha256", fixed.wrong(pin))
    altered = cwd / "invalid-064.json"
    false_rows = deepcopy(doc)
    false_rows["candidate"]["results"][1]["observed"] = 2
    controls = [(raw + b" ", pin), (fixed.wire(false_rows), None),
                (fixed.wire({**doc, "unexpected": True}), None)]
    for blob, stale_pin in controls:
        with altered.open("xb") as stream:
            stream.write(blob)
        refused(altered, "--sha256", stale_pin or fixed.pin(blob))
        altered.unlink()
    fixed.need(fixed.snapshot(cwd) == local and path.read_bytes() == raw
               and (saved is None or not saved.exists()), "KEEP_064_READER_DRIFT")
    return pin


def _pinned_browser_069(ui, driver, launcher, cwd, missing, retired, raw, pin):
    """Reopen the actual saved bytes in a fresh ordinary-user read-only panel."""
    # The 064 witness runs before the old 044 loader, after its caller has
    # restored the isolated sys.path. Load only the explicitly staged sibling.
    siblings = Path(__file__).resolve(strict=True).parent
    sys.path.insert(0, str(siblings))
    try:
        import check_personal_cloud_result_view as review_view
    finally:
        sys.path.pop(0)
    ui.need(Path(review_view.__file__).resolve(strict=True)
            == siblings / "check_personal_cloud_result_view.py", "KEEP_069_044_STAGED_ORACLE")

    path = cwd / LEAF_064
    parked = path.with_name("parked-069.json")
    view = cwd / "view-069"
    view.mkdir()

    def no_paths(body):
        return (all(str(item) not in body for item in (path, parked, missing, retired, launcher.parent))
                and path.name not in body and parked.name not in body)

    frozen = ui.stamp(cwd)
    old = ui.stamp(retired)
    with ui.workspace(launcher, view, review=(path, pin)) as (child, url, code):
        path.rename(parked)
        try:
            ui.need(not path.exists() and not missing.exists() and not list(view.iterdir()),
                    "KEEP_069_SNAPSHOT_PRECONDITION")
            driver.call("POST", "/url", {"url": url})
            unpaired = driver.text("body")
            ui.need(pin not in unpaired and no_paths(unpaired), "KEEP_069_UNPAIRED")
            driver.call("POST", driver.element("#code") + "/value", {"text": code})
            driver.click("pair", "配对")
            ui.need(no_paths(driver.text("body"))
                    and driver.element("#task-result-review")
                    and "固定合成 · 纯数据 · 仅供审阅" in driver.text("#review-pinned-scope")
                    and driver.text("#review-pin") == "MATCH"
                    and driver.text("#review-sha256") == pin
                    and "UNVERIFIED" in driver.text("#review-origin")
                    and "来源未认证" in driver.text("#review-origin")
                    and "未发布" in driver.text("#review-release")
                    and not driver.call("POST", "/elements", {"using": "css selector",
                              "value": "#review-task,#review-diff,input[type=file]"}),
                    "KEEP_069_VISIBLE_BINDING")
            rows = tuple(tuple(driver.text(f"#review-case-{i} td:nth-child({n})")
                               for n in range(1, 7)) for i in range(2))
            ui.need(rows == review_view.ROWS, "KEEP_069_ORDERED_ROWS")
            ui.need(len(driver.call("POST", "/elements", {"using": "css selector", "value": "form"})) == 1
                    and driver.prop("form", "action").endswith("/stop"), "KEEP_069_STOP_ONLY")
            driver.click("stop", "停止")
            stopped = driver.text("body")
            ui.need("已停止" in stopped and pin not in stopped and no_paths(stopped), "KEEP_069_STOP")
            ui.closed(child, url, 0)
        finally:
            parked.rename(path)
    ui.need(ui.stamp(cwd) == frozen and ui.stamp(retired) == old
            and not missing.exists() and path.read_bytes() == raw, "KEEP_069_NO_FILE_DRIFT")

    def refused(file, digest):
        before = ui.stamp(cwd)
        proc = fixed.run(launcher, view, "workspace", "--review-result",
                         "--file", file, "--sha256", digest)
        ui.need(proc.returncode == 2 and not proc.stdout
                and proc.stderr.strip() == b"WORKSPACE_HOLD"
                and before == ui.stamp(cwd), "KEEP_069_EXPECTED_BROWSER_DENIAL")

    refused(path, fixed.wrong(pin))
    doc = fixed.exact_json(raw)
    doc["candidate"]["results"][1]["observed"] = 2
    malformed = cwd / "repinned-069.json"
    blob = fixed.wire(doc)
    with malformed.open("xb") as stream:
        stream.write(blob)
    try:
        refused(malformed, fixed.pin(blob))
    finally:
        malformed.unlink()
    ui.need(ui.stamp(cwd) == frozen and ui.stamp(retired) == old,
            "KEEP_069_REFUSALS_NO_FILE_DRIFT")
    return dict(rows=[list(row) for row in rows], pin="MATCH", origin="UNVERIFIED",
                wrong_pin_refused=True, repinned_wrong_observation_refused=True,
                file_absent_during_review=True, stopped_and_listener_closed=True,
                no_file_or_project_drift=True)


class Retention064:
    def __init__(self, data):
        self.data = data

    def early(self, ui, driver, home, url):
        ui.need(not driver.call("POST", "/elements", {"using":"css selector",
                "value":"#retain-result"}) and not (home / LEAF_064).exists(),
                "KEEP_064_ACTION_TOO_EARLY")
        before = ui.stamp(home)
        body, end = ui.fetch_markup(url, "/retain-result", 403, {"nonce":"0"*48})
        ui.need(b"HOLD" in body and not end.forms and ui.stamp(home) == before,
                "KEEP_064_EARLY_DENIAL")

    def keep(self, ui, driver, home, url, approval_nonces):
        self.driver = driver
        file = home / LEAF_064
        ui.need(not file.exists() and "VERIFIED" in driver.text("#result"),
                "KEEP_064_DEFAULT_CREATED")
        nonce = driver.prop(SELECTOR_064, "value")
        ui.need(type(nonce) is str and re.fullmatch("[0-9a-f]{48}", nonce)
                and nonce not in approval_nonces and nonce not in driver.text("body"),
                "KEEP_064_DISTINCT_NONCE")
        frozen = ui.stamp(home)
        wrong = ("1" if nonce[0] == "0" else "0") + nonce[1:]
        for invalid in (wrong, sorted(approval_nonces)[0]):
            body, end = ui.fetch_markup(url, "/retain-result", 403, {"nonce":invalid})
            ui.need(b"HOLD" in body and not end.forms and ui.stamp(home) == frozen,
                    "KEEP_064_CURRENT_NONCE_DENIAL")
        driver.click("retain-result", "本地留存这次结果")
        ui.need("VERIFIED" in driver.text("#result") and driver.text("#retention") == "SAVED"
                and driver.text("#result-path") == home.name + "/" + LEAF_064
                and not driver.call("POST", "/elements", {"using":"css selector",
                "value":"#retain-result,#apply,#test"}), "KEEP_064_BROWSER_SAVE")
        meta = file.lstat()
        ui.need(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and 0 < meta.st_size <= 8192
                and not meta.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
                and file.resolve(strict=True) == file, "KEEP_064_SAFE_LEAF")
        with file.open("rb") as stream:
            raw = stream.read(8193)
        ui.need(len(raw) == meta.st_size and driver.text("#result-sha256") == fixed.pin(raw),
                "KEEP_064_SAVED_BYTES")
        published = ui.stamp(home)
        body, end = ui.fetch_markup(url, "/retain-result", 403, {"nonce":nonce})
        ui.need(b"HOLD" in body and not end.forms and ui.stamp(home) == published
                and file.read_bytes() == raw, "KEEP_064_REPEAT_DENIAL")
        self.data.update(early_refused=True, wrong_nonce_refused=True, old_approval_nonce_refused=True,
                         duplicate_refused=True, file_missing_until_click=True,
                         positive_browser_click=True, bounded_private_file=True)
        return raw

    def after(self, ui, launcher, cwd, home, raw, left, right):
        file = home / LEAF_064
        ui.need(file.read_bytes() == raw, "KEEP_064_AFTER_STOP")
        before = ui.stamp(home)
        retired = home.rename(cwd / "retired-064")
        ui.need(not home.exists() and not file.exists(), "KEEP_064_OLD_PATH_STILL_PRESENT")
        receiver = cwd / "recipient-064"
        pin = _one_reader_064(launcher, receiver, file, raw, left, right)
        proof = _pinned_browser_069(ui, self.driver, launcher, receiver, file, retired, raw, pin)
        ui.need(before == ui.stamp(retired), "KEEP_064_ORIGINAL_CHANGED")
        self.data.update(status=STATUS_064, result_sha256=pin, bytes_retained=len(raw),
                         original_path_absent=True, after_stop_and_fresh_reader=True,
                         pinned_browser_snapshot_review_069=proof, formal_acceptance=False,
                         release=False, authorized_dispatch=False, packet_relay=False,
                         wrong_pin_rejected=True, missing_pin_rejected=True,
                         modified_input_rejected=True)


def linux_retention_064(installation, root):
    fixed.need(sys.platform.startswith("linux") and os.geteuid() != 0,
               "KEEP_064_LINUX_NONROOT")
    installed, root = (Path(value).resolve(strict=True) for value in (installation, root))
    fixed.need(not root.is_relative_to(installed) and not installed.is_relative_to(root / "read-064"),
               "KEEP_064_LINUX_OUTSIDE_INSTALL")
    sys.path.insert(0, str(installed))
    try:
        from distillflow import patch_transaction as tx, task_result_handoff as retained
    finally:
        sys.path.pop(0)
    for module in (tx, retained):
        fixed.need(Path(module.__file__).resolve(strict=True).parent == installed / "distillflow",
                   "KEEP_064_LINUX_INSTALLED_MODULES")
    fixture = tx._half_fixture()
    source, candidate = (fixture[key].encode("utf-8") for key in ("source_utf8", "candidate_utf8"))
    fixed.need(source == fixed.ORIGINAL and candidate == fixed.CHANGED, "KEEP_064_LINUX_PUBLIC_FIXTURE")
    binding = tx.half_binding()
    left = tx._pinned_run(source, {"pinned_data":binding}, baseline=True)
    right = tx._pinned_run(candidate, {"pinned_data":binding}, baseline=False)
    fixed.need(binding == BOUND and left == expected_arm(True) and right == expected_arm(False),
               "KEEP_064_LINUX_ACTUAL_EVALUATION")
    raw = retained.encode_pinned_result(left, right)
    launch = installed / "preview" / "launch.py"
    outside = root / "read-064"
    pin = _one_reader_064(launch, outside, None, raw, left, right)
    before = fixed.snapshot(outside)
    refusal = fixed.run(launch, outside, "workspace", "--half", "--pinned-data")
    fixed.need(refusal.returncode == 2 and not refusal.stdout and
               refusal.stderr.strip() == b"WORKSPACE_WINDOWS_ONLY" and
               fixed.snapshot(outside) == before, "KEEP_064_LINUX_NO_WINDOWS_WRITER")
    review = fixed.run(launch, outside, "workspace", "--review-result", "--file",
                       outside / LEAF_064, "--sha256", pin)
    fixed.need(review.returncode == 2 and not review.stdout
               and review.stderr.strip() == b"WORKSPACE_WINDOWS_ONLY"
               and fixed.snapshot(outside) == before, "KEEP_069_LINUX_NO_WINDOWS_REVIEW")
    print(fixed.wire(dict(status="INSTALLED_LINUX_PINNED_RESULT_READ_PASS_064",
                     result_sha256=pin, bytes_read=len(raw), independent_local_evaluation=True,
                     windows_producer_used=False, no_windows_writer=True, no_windows_review=True, nonroot=True,
                     packet_relay=False, release=False, formal_acceptance=False)).decode())


PILOT_SOURCE = b"def triple(n):\n    return n * 2\n"
PILOT_CANDIDATE = b"def triple(n):\n    return n * 3\n"
PILOT_CASES = (((-2,), -6), ((3,), 9))
PILOT_MODE = "PINNED_TRIPLE_DATA_074"
PILOT_PROFILE = "DF.W11.PUBLIC-TRIPLE-074.FIXTURE/1"
PILOT_POLICY_PIN = "053045524c966fc41b5e1acd085468cd94214098465bfde122643b29cb6cdf20"
PILOT_SOURCE_PIN = "3a035f1d9cdfa69675d04465bf1a62c523101140eb0be6560b540bb06f945740"
PILOT_CANDIDATE_PIN = "02059db45f36bd3bacc6a1f345b96439ca66b4d7efe2435b8ae64b6030d154ad"


def _pilot_rows(result, *, baseline):
    observed = (-4, 6) if baseline else (-6, 9)
    expected = [dict(position=i, args=list(args), expected=goal, observed=got,
                     status="mismatch" if baseline else "matched", passed=not baseline)
                for i, ((args, goal), got) in enumerate(zip(PILOT_CASES, observed))]
    return (result["role"] == ("baseline" if baseline else "candidate")
            and result["source_sha256"] == (PILOT_SOURCE_PIN if baseline else PILOT_CANDIDATE_PIN)
            and result["mode"] == PILOT_MODE and result["policy_sha256"] == PILOT_POLICY_PIN
            and result["case_count"] == 2 and result["passed"] == (0 if baseline else 2)
            and result["failed"] == (2 if baseline else 0)
            and result["status"] == ("FAIL" if baseline else "PASS")
            and result["results"] == expected)


def _pilot_status(launcher, cwd, args, expected, action="fixture-status"):
    before = fixed.snapshot(cwd)
    # Borrow only the exact installed child's existing source-verifying bootstrap.
    # Reading the immutable known literal is data handling, not importing the
    # launcher or running fixture source.
    boot = launcher.read_text(encoding="utf-8").split('_BOOTSTRAP = r"""', 1)[1].split('"""', 1)[0]
    env = {k: v for k, v in os.environ.items() if k.upper() in fixed.RUNTIME}
    proc = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", boot,
                           str(launcher.parent.parent), action, "--workspace-integer-pilot-074",
                           *map(str, args)], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=20, check=False)
    row = fixed.exact_json(proc.stdout)
    fixed.need(proc.returncode == (0 if expected == "VERIFIED" else 2)
               and not proc.stderr and row.get("status") == expected
               and row.get("release") is False and before == fixed.snapshot(cwd), "PILOT_074_COLD_READ_ONLY")
    return row


def _pilot_native_child(stage, root):
    fixed.need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
               and sys.platform == "win32" and not ctypes.windll.shell32.IsUserAnAdmin(),
               "PILOT_074_NATIVE_TOKEN")
    stage, root = (Path(x).resolve(strict=True) for x in (stage, root))
    tx, policy_module, _ = fixed.installed_modules(stage)
    sample = tx._pilot_fixture()
    proposal = tx._pilot_proposal()
    fixed.need(sample["source_utf8"].encode() == PILOT_SOURCE
               and sample["candidate_utf8"].encode() == PILOT_CANDIDATE
               and fixed.sha(sample) == "8db3815af192abd0ef13446612e3c9a5c1af63bb80fcb1ce242a8e08aedd9770",
               "PILOT_074_NATIVE_FIXTURE")
    source_root, sandbox = root / "source", root / "transactions"
    scope = PILOT_PROFILE + ":" + fixed.pin(b"074 sealed independent synthetic test witness")
    base = dict(root=sandbox, source_root=source_root, source=source_root / "logic.py",
                target="logic.py", symbol="triple", source_sha256=PILOT_SOURCE_PIN,
                proposal=proposal, candidate=PILOT_CANDIDATE, policy=sample["policy"],
                scope=scope, fixture=True, pinned_data=True, _pilot=True)

    def no_worker(*args, **kwargs):
        os._exit(75)
    tx.run_policy = policy_module.run_policy = no_worker
    for label, args in (
            ("wrong-source", {"source_sha256": fixed.pin(b"unrelated public source")}),
            ("wrong-proposal", {"proposal": b'{"different":true}'}),
            ("wrong-policy", {"policy": fixed.POLICY}),
            ("wrong-candidate", {"candidate": PILOT_SOURCE}),
            ("absent-binding", {"pinned_data": False})):
        altered = dict(base, transaction_id=label, **args)
        frozen = fixed.snapshot(root)
        try:
            tx.preview(**altered)
        except (ValueError, TypeError):
            pass
        else:
            raise RuntimeError("PILOT_074_BAD_PLAN_ACCEPTED")
        try:
            tx.execute(**altered, approve_apply="0"*64, approve_test="1"*64, _fresh_only=True)
        except (ValueError, TypeError):
            pass
        else:
            raise RuntimeError("PILOT_074_NATIVE_WRONG_INPUT_ACCEPTED")
        fixed.need(frozen == fixed.snapshot(root) and not list(sandbox.iterdir()), "PILOT_074_NATIVE_REFUSAL_WRITE")

    normal = dict(base, transaction_id="pilot-positive")
    plan = tx.preview(**normal)
    intent = plan["intent"]
    fixed.need(intent["fixture_profile"] == PILOT_PROFILE
               and intent["source_sha256"] == PILOT_SOURCE_PIN and intent["candidate_sha256"] == PILOT_CANDIDATE_PIN
               and intent["pinned_data"]["mode"] == PILOT_MODE
               and intent["pinned_data"]["policy_sha256"] == PILOT_POLICY_PIN
               and plan["intent_sha256"] == fixed.sha(intent)
               and plan["apply_sha256"] == fixed.sha(["apply-isolated", plan["intent_sha256"]])
               and plan["test_sha256"] == fixed.sha(["test-before-and-after", plan["intent_sha256"]]),
               "PILOT_074_NATIVE_BOUND_PLAN")
    result = tx.execute(**normal, approve_apply=plan["apply_sha256"], approve_test=plan["test_sha256"],
                        _fresh_only=True)
    fixed.need(result["status"] == "VERIFIED" and result["release"] is False
               and _pilot_rows(result["baseline"], baseline=True)
               and _pilot_rows(result["result"], baseline=False), "PILOT_074_LEGACY_TRIPWIRE")
    crash = dict(base, transaction_id="pilot-interrupted")
    plan = tx.preview(**crash)
    persist = tx._persist

    def hard_exit(directory, name, data, **kwargs):
        result = persist(directory, name, data, **kwargs)
        if name == "work.py" and data == PILOT_CANDIDATE:
            row, pin = fixed.exact_json((directory / "state.json").read_bytes())
            fixed.need(pin == fixed.sha(row) and row["phase"] == "APPLYING" and row["result"] is None
                       and (directory / name).read_bytes() == PILOT_CANDIDATE,
                       "PILOT_074_NOT_GENUINELY_AFTER_WRITE")
            os._exit(74)
        return result
    tx._persist = hard_exit
    tx.execute(**crash, approve_apply=plan["apply_sha256"], approve_test=plan["test_sha256"], _fresh_only=True)
    raise RuntimeError("PILOT_074_HARD_EXIT_NOT_REACHED")


def _pilot_native(stage, root):
    root.mkdir()
    (root / "source").mkdir()
    (root / "transactions").mkdir()
    (root / "source/logic.py").write_bytes(PILOT_SOURCE)
    (root / "source/neighbor.txt").write_bytes(b"unchanged public witness\n")
    frozen = fixed.snapshot(root / "source")
    env = {k: v for k, v in os.environ.items() if k.upper() in fixed.RUNTIME}
    proc = subprocess.run([sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve(strict=True)),
                           "--pilot-074-hard-exit", str(stage), str(root)], cwd=root, env=env,
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=65, check=False)
    fixed.need(proc.returncode == 74 and not proc.stdout and not proc.stderr, "PILOT_074_NATIVE_INTERRUPT")
    launch, sandbox = stage / "preview/launch.py", root / "transactions"
    folder = sandbox / "tx-pilot-interrupted"
    row, pin = fixed.exact_json((folder / "state.json").read_bytes())
    fixed.need(pin == fixed.sha(row) and row["phase"] == "APPLYING" and row["result"] is None
               and (folder / "work.py").read_bytes() == PILOT_CANDIDATE
               and (folder / "before.bin").read_bytes() == PILOT_SOURCE and frozen == fixed.snapshot(root / "source"),
               "PILOT_074_NATIVE_INTERRUPTED_STATE")
    args = ("--root", sandbox, "--transaction-id", "pilot-interrupted", "--intent-sha256", fixed.sha(row["intent"]))
    for action in ("fixture-status", "fixture-recover"):
        cold = _pilot_status(launch, root, args, "HOLD", action=action)
        fixed.need(cold["reason"] == "PILOT_INTERRUPTION_NO_REPLAY" and not cold.get("delivery")
                   and cold["restored"] is False and cold["result"] is None, "PILOT_074_INTERRUPTED_HOLD")
    return dict(hard_exit=74, native_fail_on_legacy=True, initial_phase="APPLYING",
                fresh_installed_status="HOLD", fresh_installed_recovery="HOLD_NO_REPLAY",
                source_and_neighbor_unchanged=True, no_resume_or_retry=True)


def _visit_pilot_074(ui, driver, launch, cwd, outcome):
    ui.need(fixed.pin(PILOT_SOURCE) == PILOT_SOURCE_PIN
            and fixed.pin(PILOT_CANDIDATE) == PILOT_CANDIDATE_PIN, "PILOT_074_BYTE_ORACLE")
    with ui.workspace(launch, cwd, integer_pilot=True) as (child, url, code):
        (home,) = cwd.glob("df24-*")
        driver.call("POST", "/url", {"url": url})
        driver.call("POST", driver.element("#code") + "/value", {"text": code})
        driver.click("pair", "配对")
        ui.need("Correct the integer triple result." in driver.text("body")
                and "public-triple-074-fixture" in driver.text("body")
                and not (home / "source").exists() and not list((home / "transactions").glob("tx-*")),
                "PILOT_074_NO_UNPAIRED_EFFECT")
        driver.click("approve", "批准本地快照")
        source = home / "source"
        selected = source / "logic.py"
        ui.need(selected.read_bytes() == PILOT_SOURCE, "PILOT_074_SOURCE")
        frozen = ui.stamp(source)
        driver.click("preview", "核对并预览")
        if driver.prop("details", "open") is False:
            driver.call("POST", driver.element("details > summary") + "/click", {})
        txid = driver.text("#txid")
        intent = driver.text("#intent")
        apply = fixed.sha(["apply-isolated", intent])
        test = fixed.sha(["test-before-and-after", intent])
        sandbox = home / "transactions"
        txdir = sandbox / ("tx-" + txid)
        ui.need(re.fullmatch("[a-f0-9]{32}", txid) and re.fullmatch("[a-f0-9]{64}", intent)
                and driver.text("#proposed") == PILOT_CANDIDATE_PIN
                and driver.text("#verification-mode") == PILOT_MODE and not txdir.exists(),
                "PILOT_074_PREVIEW_PINS")
        apply_nonce = driver.prop("form[action='/apply'] input[name=nonce]", "value")
        ui.need(driver.text("#apply-sha256") == apply and driver.prop("#apply-input", "value") == "",
                "PILOT_074_APPLY_CONFIRMATION")
        driver.call("POST", driver.element("#apply-input") + "/value", {"text": apply})
        driver.click("apply", "确认隔离应用意愿")
        if driver.prop("details", "open") is False:
            driver.call("POST", driver.element("details > summary") + "/click", {})
        test_nonce = driver.prop("form[action='/test'] input[name=nonce]", "value")
        ui.need(re.fullmatch("[a-f0-9]{48}", apply_nonce) and re.fullmatch("[a-f0-9]{48}", test_nonce)
                and apply_nonce != test_nonce and apply != test and not txdir.exists()
                and driver.text("#test-sha256") == test and driver.prop("#test-input", "value") == "",
                "PILOT_074_SEPARATE_CONFIRMATIONS")
        if outcome == "positive":
            driver.call("POST", driver.element("#test-input") + "/value", {"text": test})
            driver.click("test", "批准测试并执行一次")
            ui.need("VERIFIED" in driver.text("#result") and "release=false" in driver.text("#result")
                    and "[-4, 6] 0/2" in driver.text("#baseline")
                    and "[-6, 9] 2/2" in driver.text("#candidate")
                    and (txdir / "work.py").read_bytes() == PILOT_CANDIDATE
                    and (txdir / "before.bin").read_bytes() == PILOT_SOURCE
                    and list(sandbox.iterdir()) == [txdir], "PILOT_074_BROWSER_POSITIVE")
        else:
            nonce = apply_nonce if outcome == "stale" else test_nonce
            controls = {"nonce": nonce}
            if outcome != "missing":
                controls["digest"] = apply if outcome == "swapped" else test
            body, _ = ui.fetch_markup(url, "/test", 403, controls)
            ui.need(b"HOLD" in body and not txdir.exists(), "PILOT_074_BROWSER_DENIAL")
            if outcome == "swapped":
                # The valid current nonce is consumed before the wrong
                # digest is rejected; require natural terminal refusal.
                ui.closed(child, url, 2)
            else:
                # Length and stale-nonce checks run before nonce
                # consumption. Stop the still-open session explicitly.
                stop, tail = ui.fetch_markup(url, "/stop", 200, {"nonce": test_nonce})
                ui.need(b"HOLD" not in stop and not tail.forms and not txdir.exists(),
                        "PILOT_074_DENIAL_STOP")
                ui.closed(child, url, 0)
        ui.need(ui.stamp(source) == frozen and not list(home.glob("task-result*")),
                "PILOT_074_ORIGINAL_SCOPE")
        if outcome == "positive":
            driver.click("stop", "停止")
            ui.closed(child, url, 0)
    if outcome == "positive":
        args = ("--root", sandbox, "--transaction-id", txid, "--intent-sha256", intent)
        row = _pilot_status(launch, home, args, "VERIFIED")
        ui.need(row["release"] is False and _pilot_rows(row["baseline"], baseline=True)
                and _pilot_rows(row["result"], baseline=False), "PILOT_074_COLD_ROWS")
        return dict(baseline=row["baseline"], candidate=row["result"],
                    intent_sha256=intent, release=False, fresh_installed_status=True)
    return True


def verify_pilot_074(ui, driver, installed, under, report):
    out = report["integer_pilot_074"] = dict(status="HOLD")
    launch = installed / "preview" / "launch.py"
    report["phase"] = "PILOT_074_BROWSER_APPROVALS"
    for control in ("missing", "swapped", "stale"):
        out[control + "_refused"] = _visit_pilot_074(ui, driver, launch, under / ("N-" + control), control)
    out.update(_visit_pilot_074(ui, driver, launch, under / "P74", "positive"))
    out["native"] = _pilot_native(installed, under / "Native74")
    out.update(status="INSTALLED_INTEGER_PILOT_074_PASS", formal_acceptance=False)


def verify(ui, driver, installed, under, modules, report, *, retain_064=False):
    out = report["pinned_data"] = dict(status="HOLD")
    mode = sys.modules[__name__]
    launch = installed / "preview/launch.py"
    if retain_064:
        completed = browser._visit(ui, driver, launch, under/"R43",
                                   modules, report, cancel=False, bounded=mode)
        evidence = report["pinned_keep_064"] = dict(status="HOLD")
        kept = browser._visit(ui, driver, launch, under/"S64", modules, report, cancel=False,
                              bounded=mode, retention=Retention064(evidence))
        ui.need(out.get("no_result_by_default") is True and completed != kept,
                "KEEP_064_INDEPENDENT_NO_SAVE")
        evidence["separate_completed_no_save_control"] = True
        canceled = browser._visit(ui, driver, launch, under/"P43",
                                  modules, report, cancel=True, bounded=mode)
        frozen = ui.stamp(under/"P43")
    else:
        canceled = browser._visit(ui, driver, launch, under/"P43",
                                  modules, report, cancel=True, bounded=mode)
        frozen = ui.stamp(under/"P43")
        completed = browser._visit(ui, driver, launch, under/"R43",
                                   modules, report, cancel=False, bounded=mode)
    ui.need(canceled != completed and ui.stamp(under/"P43") == frozen, "PINNED_SESSION_SEPARATION")
    report["phase"] = "PINNED_HTTP_MISSING"
    http_missing_approval(ui, installed/"preview/launch.py", under/"G43", modules)
    out["missing_browser_confirmation_rejected"] = True
    report["phase"] = "PINNED_NATIVE"
    out["native"] = native(installed, under/"N43")
    out.update(status="INSTALLED_PINNED_DATA_PASS", original_and_neighbor_unchanged=True,
               process_telemetry="not_measured", formal_acceptance=False)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--linux-retention-064":
        linux_retention_064(*sys.argv[2:])
    elif len(sys.argv) == 4 and sys.argv[1] == "--pilot-074-hard-exit":
        _pilot_native_child(*sys.argv[2:])
    else:
        fixed.need(len(sys.argv) == 4 and sys.argv[1] == "--hard-exit", "PINNED_CHILD_ARGS")
        child(*sys.argv[2:])
