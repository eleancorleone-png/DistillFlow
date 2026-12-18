"""029. Credentialed 024 Firefox controls + 027 independent public fixture oracle.

No browser scripting or plan-to-execute forwarding. The separate HTTP guard
never requests an execution. All runs use fresh folders and fixed fixture data.
"""
from base64 import b64encode
import json
import re
import stat

import check_personal_cloud_result_handoff as portable

import check_personal_cloud_half_transaction as oracle


def _prepared(ui, home, modules):
    _, files, context = modules
    work = home / "work"
    spec = ui.exact((work / "edit-spec.json").read_bytes())
    attempt = ui.exact((work / "intake-attempt.json").read_bytes())
    installation = files.FileInstallation(**attempt["installation"])
    ui.need(spec["installation"] == attempt["installation"] and
            installation.project_id == oracle.PROJECT and installation.principal_id == "operator"
            and spec["symbol"] == oracle.SYMBOL and spec["target"] == oracle.TARGET
            and spec["task"] == oracle.TASK and spec["required"] == []
            and list(spec["files"]) == [oracle.TARGET] and attempt["authorized_dispatch"] is False
            and (home / "source" / oracle.TARGET).read_bytes() == oracle.ORIGINAL,
            "HALF_SPEC")
    item = spec["files"][oracle.TARGET]
    native = files.FilePersonal(installation, project_id=oracle.PROJECT, principal_id="operator",
                                mode=files.FileMode.RECOVERY)
    proof = native.reconcile(attempt["file_task_id"])
    ui.need(proof["status"] == "DELIVERED" and proof["receipt_sha256"] == item["receipt_sha256"]
            and proof["receipt"]["actual_bytes"] == len(oracle.ORIGINAL)
            and proof["receipt"]["actual_sha256"] == oracle.pin(oracle.ORIGINAL), "HALF_FILE")
    entry = context.LocalEntry(oracle.TARGET, context.LocalVersion.from_delivery(item))
    manifest = context.manifest_sha256(installation, (entry,))
    edit = oracle.sha(dict(domain="DistillFlow.OfflineEditIntent/1", manifest_sha256=manifest,
                           task_utf8_sha256=oracle.pin(oracle.TASK.encode()), symbol=oracle.SYMBOL,
                           target=oracle.TARGET, required=[]))
    return manifest, edit, proof["receipt_sha256"]


def _pins(ui, home, manifest, txid):
    ui.need(re.fullmatch("[a-f0-9]{32}", txid), "HALF_TX_ID")
    raw = (home / "evidence/preview.json").read_bytes()
    doc = ui.exact(raw)
    request = doc["request_utf8"]
    request_pin = oracle.pin(request.encode())
    messages = ui.exact(request)["messages"]
    ui.need(doc["status"] == "PREVIEW" and doc["target"] == oracle.TARGET
            and doc["symbol"] == oracle.SYMBOL and doc["manifest_sha256"] == manifest
            and doc["source_sha256"] == oracle.pin(oracle.ORIGINAL)
            and doc["selection"] == [[oracle.TARGET, 0, len(oracle.ORIGINAL)]]
            and doc["request_sha256"] == request_pin and len(messages) == 1
            and messages[0]["role"] == "user" and messages[0]["content"].startswith(
                "--- logic.py (current, byte 0) ---\n" + oracle.ORIGINAL.decode()
                + "\n--- Task ---\n" + oracle.TASK + "\n"), "HALF_REQUEST")
    project = home / "source"
    # 027's oracle normally uses its own constant transaction ID. Replace only
    # that ID with the one displayed for this fresh, empty destination.
    values = oracle.approvals(project=project, source=project / oracle.TARGET,
                              sandbox=home / "transactions", manifest=manifest,
                              request=request_pin, preview=oracle.pin(raw))[0]
    expected = dict(values, transaction_id=txid)
    intent = oracle.sha(expected)
    apply = oracle.sha(["apply-isolated", intent])
    test = oracle.sha(["test-before-and-after", intent])
    ui.need(apply != test, "HALF_PINS")
    return request, expected, intent, apply, test


def _result(ui, launcher, home, expected, intent, evidence):
    sandbox = home / "transactions"
    txid = expected["transaction_id"]
    folder = sandbox / ("tx-" + txid)
    ui.need(list(sandbox.iterdir()) == [folder] and folder.resolve(strict=True) == folder
            and (folder / "work.py").read_bytes() == oracle.CHANGED
            and (folder / "before.bin").read_bytes() == oracle.ORIGINAL, "HALF_DELIVERY")
    journal = (folder / "state.json").read_bytes()
    record, checksum = ui.exact(journal)
    left, right = record["baseline"], record["result"]
    policy = expected["policy_sha256"]
    before = oracle.expect_verdict(left, "FAIL", oracle.ORIGINAL, [(2, True), (2, False)], policy)
    after = oracle.expect_verdict(right, "PASS", oracle.CHANGED, [(2, True), (3, True)], policy)
    wanted = dict(phase="VERIFIED", reason="FIXED_POLICY_PASS", intent=expected,
                  baseline=left, result=right, restored=False)
    ui.need(oracle.wire(wanted) == oracle.wire(record) and checksum == oracle.sha(wanted),
            "HALF_JOURNAL")
    old = ui.stamp(home)
    proc = oracle.run(launcher, home, "fixture-status", "--root", sandbox,
                      "--transaction-id", txid, "--intent-sha256", intent)
    row = oracle.report(proc, "VERIFIED", "HALF_STATUS")
    terminal = dict(transaction_id=txid, intent_sha256=intent, status="VERIFIED",
                    reason="FIXED_POLICY_PASS", restored=False, release=False,
                    baseline=left, result=right, delivery=str(folder / "work.py"))
    ui.need(not proc.stderr and oracle.wire(row) == oracle.wire(terminal)
            and old == ui.stamp(home), "HALF_STATUS_MISMATCH")
    evidence.update(intent_sha256=intent, journal_sha256=oracle.pin(journal),
                    read_only_installed_status="VERIFIED", baseline=before, candidate=after,
                    source_sha256=oracle.pin(oracle.ORIGINAL), candidate_sha256=oracle.pin(oracle.CHANGED),
                    policy_sha256=policy, release=False)
    return left, right


def _empty(ui, home):
    tx = home / "transactions"
    ui.need(not tx.exists() or (tx.is_dir() and not list(tx.iterdir())), "HALF_EARLY_TX")


def _visit(ui, driver, launcher, cwd, modules, report, *, cancel, keep=False, shadow=False, bounded=None, receiver=None, first_launch_cwd=None, retention=None):
    label = ("PINNED_DATA_" if bounded else "SHADOW_" if shadow else "KEEP_" if keep else "") + ("CANCEL_" if cancel else "RUN_")
    data = (report["pinned_keep_064"] if retention else report["pinned_data"] if bounded else
            report["shadow"] if shadow else report["handoff"] if keep else report["half"])
    retained_raw = None
    report["phase"] = label + "PAIR"
    with ui.workspace(launcher, cwd, half=True, keep=keep, shadow=shadow, pinned_data=bounded is not None,
                      first_launch_cwd=first_launch_cwd) as (child, url, code):
        (home,) = cwd.glob("df24-*")
        if first_launch_cwd is not None:
            ui.need(set(cwd.iterdir()) == {home}, "FIRST_TASK_SELECTED_ROOT")
            data["initial_isolation_directory_only_in_selected_root"] = True
            data["observed_initial_entries"] = sorted(p.name for p in home.iterdir())
        source = home / "source"
        work = home / "work"
        preview = home / "evidence/preview.json"
        driver.call("POST", "/url", {"url": url})
        ui.need(driver.call("GET", "/url") == url and oracle.TASK not in driver.text("body"),
                "HALF_UNPAIRED")
        driver.call("POST", driver.element("#code") + "/value", {"text": code})
        driver.click("pair", "配对")
        ui.need(bool(driver.call("POST", "/elements", {"using":"css selector",
                "value":"#keep-result-notice"})) == keep, "HALF_CONSENT_NOTICE")
        text = driver.text("body")
        ui.need(all(label in text for label in (oracle.PROJECT, oracle.TASK, oracle.TARGET,
                oracle.SYMBOL, oracle.pin(oracle.ORIGINAL))) and ui.PROJECT not in text
                and not source.exists() and not work.exists() and not preview.exists(),
                "HALF_BEFORE_SNAPSHOT")
        _empty(ui, home)
        if first_launch_cwd is not None:
            data["pre_snapshot_no_source_work_preview_or_transaction"] = True
        if retention:
            report["phase"] = "KEEP_064_EARLY"
            retention.early(ui, driver, home, url)
        report["phase"] = label + "SNAPSHOT"
        driver.click("approve", "批准本地快照")
        manifest, edit, receipt = _prepared(ui, home, modules)
        frozen = ui.stamp(source), ui.stamp(work)
        ui.need(not preview.exists(), "HALF_EARLY_PREVIEW")
        _empty(ui, home)
        if first_launch_cwd is not None:
            data["snapshot_only_after_explicit_approval"] = True
            data["observed_approved_entries"] = sorted(p.name for p in home.iterdir())
        report["phase"] = label + "PREVIEW"
        driver.click("preview", "核对并预览")
        txid = driver.text("#txid")
        request, expected, intent, apply, test = _pins(ui, home, manifest, txid)
        if bounded:
            expected, intent, apply, test = bounded.bind(expected)
        artifact = ui.stamp(preview.parent)
        nonces = set()

        def screen(stage, value, other):
            # Open the disclosed pins with the actual summary control.
            if driver.prop("details", "open") is False:
                driver.call("POST", driver.element("details > summary") + "/click", {})
            visible = driver.text("body")
            if bounded:
                ui.need(driver.text("#verification-mode") == bounded.MODE, "PINNED_MODE_NOT_VISIBLE")
                for label, field in (("profile", "profile_sha256"), ("policy", "policy_sha256"),
                                     ("baseline", "baseline_fixture_sha256"),
                                     ("candidate", "candidate_fixture_sha256")):
                    ui.need(driver.text("#data-" + label) == bounded.BOUND[field],
                            "PINNED_DISCLOSED_DIGEST_" + label.upper())
            for key, goal in (("project", oracle.PROJECT), ("txid", txid), ("intent", intent),
                              ("edit-intent", edit), ("manifest", manifest),
                              ("policy", expected["policy_sha256"]),
                              ("proposed", expected["candidate_sha256"]), (stage + "-sha256", value)):
                ui.need(driver.text("#" + key) == goal, "VISIBLE_" + key.upper().replace("-", "_"))
            for key, goal in (("#request", request), ("#diff", oracle.DIFF)):
                ui.need(driver.prop(key, "textContent") == goal
                        and driver.text(key).split() == goal.split(), "HALF_VISIBLE_ARTIFACT")
            scoped = visible
            locator = driver.call("POST", "/elements", {"using":"css selector", "value":"#resume-root"})
            if bounded and locator:
                disclosed_root = driver.text("#resume-root")
                ui.need(disclosed_root == str(home / "transactions")
                        and driver.text("#resume-transaction-id") == txid
                        and driver.text("#resume-intent-sha256") == intent, "HALF_PINNED_RESUME_LOCATOR")
                scoped = scoped.replace(disclosed_root, "", 1)
            ui.need(all(t in visible for t in ("未发送", "隔离", "half(4) == 2", "half(5) == 3",
                    "不发布", "不重试")) and str(home) not in scoped, "HALF_SCOPE")
            ui.need(not driver.call("POST", "/elements", {"using":"css selector",
                    "value":"#" + other + ",#" + other + "-input,#result,#retain-result"}), "HALF_STAGES")
            form = "form[action='/" + stage + "'] "
            nonce = driver.prop(form + "input[name=nonce]", "value")
            ui.need(re.fullmatch("[0-9a-f]{48}", nonce) and nonce not in nonces
                    and nonce not in visible, "HALF_NONCE")
            nonces.add(nonce)
            control = form + "#" + stage + "-input"
            ui.need(driver.prop(control, "value") == "", "HALF_PREFILLED")
            _empty(ui, home)
            return control

        def enter(control, value):
            driver.call("POST", driver.element(control) + "/value", {"text":value})
            ui.need(driver.prop(control, "value") == value, "HALF_TYPED")
            _empty(ui, home)

        report["phase"] = label + "APPLY"
        enter(screen("apply", apply, "test"), apply)
        driver.click("apply", "确认隔离应用意愿")
        report["phase"] = label + "TEST"
        control = screen("test", test, "apply")
        if not cancel:
            enter(control, test)
            driver.click("test", "批准测试并执行一次")
            report["phase"] = label + "RESULT"
            body = driver.text("#result")
            ui.need("VERIFIED" in body and "release=false" in body and str(home) not in body
                    and txid in driver.text("#evidence") and "[2, 2] 1/2" in driver.text("#baseline")
                    and "[2, 3] 2/2" in driver.text("#candidate"), "HALF_VISIBLE_RESULT")
            if keep:
                shown = driver.text("#result-path")
                pin = driver.text("#result-sha256")
                ui.need(driver.text("#retention") == "SAVED"
                        and re.fullmatch("df24-[0-9a-f]{16}/task-result[.]json", shown)
                        and shown == home.name + "/task-result.json"
                        and re.fullmatch("[0-9a-f]{64}", pin), "RESULT_DISCOVERY")
            else:
                ui.need(not driver.call("POST", "/elements", {"using":"css selector",
                        "value":"#retention,#result-path,#result-sha256"}), "UNREQUESTED_RETENTION")
            if retention:
                report["phase"] = "KEEP_064_DONE_SAVE"
                retained_raw = retention.keep(ui, driver, home, url, nonces)
        if shadow and not cancel:
            report["phase"] = "SHADOW_COMPARISON"
            before = ui.stamp(home)
            initial = driver.prop("#shadow-stable", "textContent")
            stable = json.loads(initial)
            ui.need(stable["schema"] == "DF.W13.STABLE_PREVIEW/1"
                    and stable["rule"] == "stable-observe-v1" and stable["input"] == 4
                    and stable["execution"] == "NOT_RUN"
                    and not driver.call("POST", "/elements", {"using":"css selector",
                    "value":"#shadow-comparison"}), "SHADOW_INITIAL")

            def choose(action, status):
                driver.call("POST", driver.element("#shadow-" + action) + "/click", {})
                output = json.loads(driver.prop("#shadow-comparison", "textContent"))
                ui.need(output["status"] == status and output["execution"] == "NOT_RUN"
                        and output["authorized_dispatch"] is False and output["applied"] is False
                        and ui.stamp(home) == before
                        and not driver.call("POST", "/elements", {"using":"css selector",
                        "value":"#apply,#test,#apply-input,#test-input"}), "SHADOW_FENCE")
                return output, driver.prop("#shadow-stable", "textContent")

            match, same = choose("match", "SHADOW_DIFFERENCE")
            ui.need(same == initial and type(match["difference"]) is dict
                    and match["difference"]["member"] == 0
                    and match["difference"]["before"] != match["difference"]["after"]
                    and match["observation"] == {"input":4, "observed":2, "arm":"isolated_candidate"},
                    "SHADOW_MATCH")
            ignored, same = choose("ignore", "SHADOW_IGNORED")
            ui.need(same == initial and ignored["difference"] is None, "SHADOW_IGNORE")
            other, stable_other = choose("other", "NOT_APPLICABLE")
            ui.need(json.loads(stable_other)["input"] == 6 and stable_other != initial
                    and other["observation"] is None and other["difference"] is None,
                    "SHADOW_NONMATCH")
            repeat, same = choose("match", "SHADOW_DIFFERENCE")
            ui.need(same == initial and repeat == match, "SHADOW_MATCH_DRIFT")
            data.update(status="INSTALLED_W13_SHADOW_PASS", stable_byte_identity=True,
                        stable_sha256=oracle.pin(initial.encode("utf-8")),
                        second_execution_not_offered=True, no_persistent_change_observed=True,
                        matched_input=4, nonmatching_input=6, formal_acceptance=False)
        elif not cancel:
            ui.need(not driver.call("POST", "/elements", {"using":"css selector",
                    "value":"#shadow-stable,#shadow-comparison,#shadow-match,#shadow-other,#shadow-ignore"}),
                    "SHADOW_NOT_REQUESTED")
        report["phase"] = label + "STOP"
        driver.click("stop", "停止")
        ui.need("已停止" in driver.text("body"), "HALF_STOP")
        ui.closed(child, url, 0)
        if keep and not cancel:
            report["phase"] = "KEEP_AFTER_EXIT"
            path = cwd / shown
            meta = path.lstat()
            ui.need(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and 0 < meta.st_size <= 8192
                    and not meta.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
                    and path.resolve(strict=True) == path, "HANDOFF_FILE")
            with path.open("rb") as stream:
                raw = stream.read(8193)
            ui.need(len(raw) == meta.st_size and raw == portable.allowed()
                    and oracle.pin(raw) == pin, "HANDOFF_PUBLIC_SHAPE")
        elif not retention:
            ui.need("task-result.json" not in {p.name for p in home.iterdir()}, "UNREQUESTED_RESULT")
            data["no_result_after_cancel" if cancel else "no_result_by_default"] = True
        if cancel:
            _empty(ui, home)
            data["browser_stop_between_approvals_no_transaction"] = True
        else:
            report["phase"] = label + "STATUS"
            read_result = bounded.browser_result if bounded else _result
            left, right = read_result(ui, launcher, home, expected, intent, data)
            data.update(request_sha256=oracle.pin(request.encode()), diff_sha256=oracle.pin(oracle.DIFF.encode()),
                        file_receipt_sha256=receipt, manifest_sha256=manifest, edit_intent_sha256=edit,
                        distinct_stage_nonces=len(nonces), empty_inputs_typed_separately=True,
                        exact_request_and_diff_on_both_screens=True, visible_verdict=True,
                        approval_source="CI_027_ORACLE_NEW_SESSION_NOT_HUMAN_OR_EXTERNAL_AUTHORITY")
        ui.need(frozen == (ui.stamp(source), ui.stamp(work)) and artifact == ui.stamp(preview.parent),
                "HALF_INPUT_CHANGED")
        if retention:
            report["phase"] = "KEEP_064_FRESH_READER"
            ui.need(retained_raw is not None, "KEEP_064_NO_SAVED_OUTPUT")
            retention.after(ui, launcher, cwd, home, retained_raw, left, right)
        if keep and not cancel:
            report["phase"] = "KEEP_SEPARATE_READER"
            doc = ui.exact(raw)
            ui.need(oracle.wire([doc["baseline"], doc["candidate"]]) == oracle.wire([left, right])
                    and doc["task_utf8"] == oracle.TASK and doc["plan"]["diff"] == oracle.DIFF
                    and all(doc["plan"][k] == expected[k] for k in doc["plan"] if k != "diff"),
                    "HANDOFF_OBSERVATIONS")
            before = ui.stamp(home)
            retired = home.rename(cwd / "retired")
            ui.need(not home.exists() and not path.exists(), "OLD_ROOT_STILL_PRESENT")
            portable.review(launcher, cwd / "recipient", raw, pin)
            if receiver is not None:
                report["phase"] = "RESULT_VIEW"
                receiver.verify(ui, driver, launcher, cwd / "view", cwd / "recipient/task-result.json",
                                raw, pin, home, retired, report)
            ui.need(not home.exists() and before == ui.stamp(retired), "ORIGINAL_CHANGED")
            data.update(status="INSTALLED_WINDOWS_TASK_RESULT_PASS", result_sha256=pin,
                        bytes_received=len(raw), after_stop_exit=True, same_run_status_matched=True,
                        original_path_absent=True, pin="MATCH", origin="UNVERIFIED",
                        wrong_pin_rejected=True, modified_input_rejected=True,
                        authorized_dispatch=False, formal_acceptance=False)
            # Captured pipe only. The trusted parent removes this from its receipt
            # and performs a second independent allowlist check after clean-up.
            report["_relay_b64"] = b64encode(raw).decode("ascii")
        return txid


def _http(ui, launcher, cwd, report):
    report["phase"] = "HALF_HTTP"
    with ui.workspace(launcher, cwd, half=True) as (child, url, code):
        (home,) = cwd.glob("df24-*")
        _, pair = ui.fetch_markup(url, "/pair", 200, {"code":code})
        first = {"nonce":pair.nonces["/approve"]}
        _, prepared = ui.fetch_markup(url, "/approve", 200, first)
        frozen = ui.stamp(home / "source"), ui.stamp(home / "work")
        ui.fetch_markup(url, "/approve", 403, first)
        _, plan = ui.fetch_markup(url, "/preview", 200, {"nonce":prepared.nonces["/preview"]})
        _empty(ui, home)
        body, end = ui.fetch_markup(url, "/apply", 403, {"nonce":plan.nonces["/apply"], "digest":"0"*64})
        ui.need(b"HOLD" in body and not end.forms and oracle.TASK.encode() not in body, "HALF_HTTP_HOLD")
        ui.closed(child, url, 2)
        _empty(ui, home)
        ui.need(frozen == (ui.stamp(home / "source"), ui.stamp(home / "work")), "HALF_HTTP_DRIFT")
        report["half"]["direct_http_only"] = dict(replayed_approve=403, wrong_apply=403,
                                                   no_transaction=True)


def verify(ui, driver, installed, root, modules, report, *, shadow=False, receiver=None):
    launcher = installed / "preview/launch.py"
    data = report["half"] = dict(status="HOLD", process_telemetry="not_measured")
    first = _visit(ui, driver, launcher, root/"C", modules, report, cancel=True)
    retained = ui.stamp(root / "C")
    second = _visit(ui, driver, launcher, root/"D", modules, report, cancel=False)
    finished = ui.stamp(root / "D")
    _http(ui, launcher, root/"E", report)
    report["handoff"] = dict(status="HOLD")
    cancelled = _visit(ui, driver, launcher, root/"J", modules, report, cancel=True, keep=True)
    stopped = ui.stamp(root/"J")
    delivered = _visit(ui, driver, launcher, root/"K", modules, report, cancel=False, keep=True, receiver=receiver)
    ui.need(len({first, second, cancelled, delivered}) == 4 and stopped == ui.stamp(root/"J")
            and retained == ui.stamp(root/"C") and finished == ui.stamp(root/"D"),
            "HALF_CROSS_SESSION")
    if shadow:
        report["shadow"] = dict(status="HOLD")
        extra = _visit(ui, driver, launcher, root/"N", modules, report, cancel=False, shadow=True)
        ui.need(extra not in {first, second, cancelled, delivered}, "SHADOW_CROSS_SESSION")
    data.update(status="INSTALLED_W12_HALF_BROWSER_PASS", source_and_non_target_stores_unchanged=True)
