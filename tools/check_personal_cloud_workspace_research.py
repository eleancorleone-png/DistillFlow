"""032: compare the installed Firefox report to the independent 030 public oracle.

No browser scripting, clipboard transfer, payload logs, instrumented driver or
raw-HTTP proof in place of UI. Controller tests measure broker reads separately.
"""
import json
import re

import check_personal_cloud_task_reuse as oracle


_HISTORY = f"{oracle.HISTORY}:{oracle.PATH}:67"
_CURRENT = oracle.CURRENT[0].decode().replace("\r\n", "\n")
_REFERENCE = oracle.BODIES[0].decode()
_APPROVE = "批准读取并预览离线指令"
_PREVIEW = "#research-unsent,#research-instruction"


def _visit(ui, driver, launcher, cwd, report, case):
    evidence = report["research"]

    def absent(selectors):
        return not driver.call("POST", "/elements", {"using":"css selector", "value":selectors})

    def nonce(route):
        value = driver.prop(f"form[action='/{route}'] input[name=nonce]", "value")
        ui.need(re.fullmatch("[0-9a-f]{48}", value) and value not in driver.text("body"), "R_NONCE")
        return value

    def projected(key, expected):
        ui.need(driver.prop(key, "textContent") == expected
                and driver.text(key).split() == expected.split(), "R_PROJECT_" + key[1:].upper())

    report["phase"] = "R_" + case + "_PAIR"
    with ui.workspace(launcher, cwd, research=True) as (child, url, code):
        driver.call("POST", "/url", {"url":url})
        ui.need(driver.call("GET", "/url") == url
                and absent("#discover,#unmatched,#approve,#reference,#receipt,input[name=nonce]")
                and absent(_PREVIEW) and "Goal: run" not in driver.text("body"), "R_UNPAIRED")
        driver.call("POST", driver.element("#code") + "/value", {"text":code})
        driver.click("pair", "配对")
        ui.need(absent("#approve,#receipt,#reference,#history")
                and driver.text("#discover") == "检查任务 A"
                and driver.text("#unmatched") == "检查任务 B"
                and code not in driver.text("body"), "R_NO_APPROVAL_AT_PAIR")
        route = "unmatched" if case == "MISS" else "discover"
        first = nonce(route)
        report["phase"] = "R_" + case + "_CHECK"
        driver.click(route, "检查任务 B" if case == "MISS" else "检查任务 A")
        view = driver.text("body")
        ui.need(absent("#reference,#receipt,#history,#discover,#unmatched")
                and "NO_READ_REQUESTED" in view and "PREPARED" not in view
                and absent(_PREVIEW) and "reference_only" not in view and oracle.HISTORY not in view, "R_BEFORE_READ")
        if case == "MISS":
            ui.need("NO_MATCH" in view and "证据不足" in view
                    and "Do not delete logs" in view and absent("#approve"), "R_NO_MATCH")
            evidence["no_match_no_approval_control"] = True
        else:
            ui.need("MATCH" in view and "NO_MATCH" not in view and oracle.WHY[0] in view
                    and "Do not save backups" in view and "Keep logs" in view
                    and driver.text("#approve") == _APPROVE
                    and "READ_REFERENCE_AND_COMPILE_UNSENT" == driver.call("GET", driver.element("#research-unsent-purpose") + "/attribute/data-purpose") and first != nonce("approve"),
                    "R_MATCH_ONLY")
            if case == "APPROVE":
                report["phase"] = "R_REPORT"
                driver.click("approve", _APPROVE)
                view = driver.text("body")
                ui.need(all(x in view for x in ("PREPARED", "reference_only", "待验证", "未发送",
                                                 oracle.WHY[0]))
                        and all(x not in view for x in (oracle.WHY[1], "Suggestion: Do save",
                                                        str(cwd), first, code))
                        and absent("#approve,#discover,#unmatched"), "R_REPORT_SCOPE")
                projected("#current", _CURRENT)
                projected("#constraints", "Do not save backups\nKeep logs")
                projected("#reference", _REFERENCE)
                projected("#history", _HISTORY)
                ui.need(driver.prop("#research-unsent", "open") is False
                        and absent("#research-unsent #reference,#research-unsent form,#research-unsent script"),
                        "R_UNSENT_INITIALLY_COLLAPSED_AND_SEPARATE")
                initial_url = driver.call("GET", "/url")
                driver.call("POST", driver.element("#research-unsent summary") + "/click", {})
                raw = driver.prop("#research-instruction", "textContent")
                item = driver.element("#research-instruction")
                ui.need(driver.prop("#research-unsent", "open") is True
                        and driver.call("GET", "/url") == initial_url
                        and ui.sha(raw.encode()) == driver.call("GET", item + "/attribute/data-sha256")
                        and ui.sha(oracle.CURRENT[0]) ==
                            driver.call("GET", item + "/attribute/data-source-sha256"),
                        "R_UNSENT_SOURCE_AND_DIGEST")
                expected = oracle.expected_ir(oracle.TASK, oracle.CURRENT[0],
                                              oracle.ROLES[0] + (("confirmed", "Keep logs"),),
                                              (("literal", 6, 9),))
                ui.need(json.loads(raw) == expected and _REFERENCE not in raw, "R_UNSENT_EXACT_IR")
                evidence["unsent_preview_071"] = dict(explicit_local_purpose=True, collapsed=True,
                                                       source_sha256=ui.sha(oracle.CURRENT[0]),
                                                       instruction_sha256=ui.sha(raw.encode()),
                                                       independent_reference=True)
                receipt = driver.text("#receipt")
                ui.need(re.fullmatch("[a-f0-9]{64}", receipt), "R_RECEIPT")
                evidence.update(current_dom_lf_sha256=ui.sha(_CURRENT.encode()),
                                reference_sha256=ui.sha(_REFERENCE.encode()),
                                source_line=67, receipt_sha256_displayed=receipt,
                                oracle="030_FIXED_PUBLIC_EXPECTATIONS_NOT_CROSS_SESSION_RECEIPT",
                                explicit_approval="SEPARATE_FIREFOX_CLICK_NOT_OWNER_AUTHORITY")
        report["phase"] = "R_" + case + "_STOP"
        driver.click("stop", "停止")
        ui.need("已停止" in driver.text("body") and "Goal: run" not in driver.text("body")
                and absent("#receipt,#reference,#history,#approve") and absent(_PREVIEW), "R_STOP")
        ui.closed(child, url, 0)
        if case == "CANCEL":
            evidence["browser_stop_before_approval"] = True


def _http(ui, launcher, cwd, report):
    report["phase"] = "R_HTTP"
    with ui.workspace(launcher, cwd, research=True) as (child, url, code):
        _, pair = ui.fetch_markup(url, "/pair", 200, {"code":code})
        _, match = ui.fetch_markup(url, "/discover", 200, {"nonce":pair.nonces["/discover"]})
        action = {"nonce":match.nonces["/approve"]}
        _, ready = ui.fetch_markup(url, "/approve", 200, action)
        ui.need({"receipt", "reference", "history"} <= ready.ids and ready.forms == {"/stop"},
                "R_HTTP_READY")
        raw, denied = ui.fetch_markup(url, "/approve", 403, action)
        ui.need(not denied.forms and not {"receipt", "reference", "history"}.intersection(denied.ids)
                and all(word not in raw for word in (b"Goal: run", b"reference_only",
                                                     oracle.HISTORY.encode(), action["nonce"].encode())),
                "R_REPLAY_DISCLOSURE")
        ui.fetch_markup(url, "/stop", 200, {"nonce":ready.nonces["/stop"]})
        ui.closed(child, url, 0)
        report["research"]["direct_http_only"] = dict(replay=403, report_redelivered=False)


def verify(ui, driver, installed, root, report):
    launcher = installed / "preview/launch.py"
    data = report["research"] = dict(status="HOLD", formal_acceptance=False,
                                    broker_counts="SEPARATE_CONTROLLED_TESTS_NOT_BROWSER",
                                    physical_io="NOT_MEASURED")
    for case in ("CANCEL", "MISS", "APPROVE"):
        _visit(ui, driver, launcher, root / ("R" + case), report, case)
    _http(ui, launcher, root / "RHTTP", report)
    with ui.workspace(launcher, root / "RLEGACY", research=True) as (child, url, code):
        _, paired = ui.fetch_markup(url, "/pair", 200, {"code":code})
        former = paired.nonces["/discover"]
        _, matched = ui.fetch_markup(url, "/discover", 200, {"nonce":former})
        raw, denied = ui.fetch_markup(url, "/approve", 403, {"nonce":former})
        ui.need(not denied.forms and not {"research-unsent", "research-instruction",
                                        "reference", "receipt"}.intersection(denied.ids)
                and b"Goal: run" not in raw and b"reference_only" not in raw,
                "R_LEGACY_NONCE_REFUSED_WITHOUT_DELIVERY")
        ui.fetch_markup(url, "/stop", 200, {"nonce":matched.nonces["/stop"]})
        ui.closed(child, url, 0)
        data["unsent_preview_071"]["previous_phase_nonce_refused"] = True
    data.update(status="INSTALLED_W12_RESEARCH_BROWSER_PASS")
