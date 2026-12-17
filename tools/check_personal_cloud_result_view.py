"""044 independent installed receiver witness, fixed public 035 fixture only."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

import check_personal_cloud_half_transaction as oracle
import check_personal_cloud_result_handoff as portable


PIN = "041703b9a64d3efc0d3215fca37ee5048fcb6ff63d9c0eb4d27450be8f23cda6"
ROWS = (("4", "2", "2", "MATCH", "2", "MATCH"),
        ("5", "3", "2", "MISMATCH", "3", "MATCH"))


def _negative(ui, launch, cwd, file, pin, raw):
    syntax, hold = b"WORKSPACE_ARGUMENTS_OR_RUNTIME", b"WORKSPACE_HOLD"
    flags = ["--review-result", "--file", str(file), "--sha256", pin]
    checks = [
        ("missing_pin", flags[:-2], syntax),
        ("duplicate_pin", [*flags, "--sha256", pin], syntax),
        ("malformed_pin", [*flags[:-1], "not-a-digest"], syntax),
        ("other_mode", [*flags, "--half"], syntax),
        ("relative_path", ["--review-result", "--file", file.name, "--sha256", pin], None),
        ("wrong_pin", [*flags[:-1], oracle.wrong(pin)], hold),
    ]
    for label, data in (
        ("modified_bytes", raw + b" "),
        ("wrong_schema", raw.replace(b"RESULT/1", b"RESULT/2")),
        ("over_limit", b" " * 8193),
    ):
        bad = cwd.parent / ("DF_V44_TEST_" + label + ".json")
        bad.write_bytes(data)
        # For schema and limit controls the supplied digest is independently
        # correct, so a stale digest cannot stand in for parser/bound refusal.
        bad_pin = pin if label == "modified_bytes" else sha256(data).hexdigest()
        checks.append((label, ["--review-result", "--file", str(bad), "--sha256", bad_pin], hold))
    frozen = ui.stamp(cwd.parent)
    for label, args, error in checks:
        proc = subprocess.run(
            [sys.executable, "-I", "-B", "-S", str(launch), "workspace", *args],
            cwd=cwd, env={k: v for k, v in os.environ.items() if k.upper() in ui.RUNTIME},
            stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=False,
        )
        ui.need(proc.returncode == 2 and not proc.stdout
                and proc.stderr.strip() in ((syntax, hold) if error is None else (error,))
                and frozen == ui.stamp(cwd.parent), "RESULT_VIEW_REJECT_" + label)
    return [label for label, _, _ in checks]


def verify(ui, driver, launch, cwd, file, raw, pin, missing, retired, report):
    evidence = report["result_view"] = dict(status="HOLD")
    ui.need(not missing.exists() and retired.is_dir() and file.is_absolute()
            and file.read_bytes() == raw == portable.allowed() and len(raw) == 1799
            and sha256(raw).hexdigest() == pin == PIN, "RESULT_VIEW_EXACT_PRODUCED_INPUT")
    cwd.mkdir()
    parked = file.with_name("DF_V44_TEST_PARKED.json")
    def absent_path(body):
        return (all(str(candidate) not in body
                    for candidate in (file, parked, missing, retired, launch.parent))
                and file.name not in body and parked.name not in body)
    old = ui.stamp(retired)
    original = ui.stamp(file.parent)
    with ui.workspace(launch, cwd, review=(file, pin)) as (child, url, code):
        driver.call("POST", "/url", {"url": url})
        unpaired = driver.text("body")
        ui.need(oracle.TASK not in unpaired and pin not in unpaired and absent_path(unpaired),
                "RESULT_VIEW_UNPAIRED")
        content, pair = ui.fetch_markup(url, "/", 200)
        ui.need(pair.forms == {"/pair"} and oracle.TASK.encode() not in content
                and pin.encode() not in content, "RESULT_VIEW_PAIR_FORM")
        wrong = ("1" if code[0] == "0" else "0") + code[1:]
        body, end = ui.fetch_markup(url, "/pair", 403, {"code": wrong})
        ui.need(b"HOLD" in body and not end.forms and pin.encode() not in body
                and oracle.TASK.encode() not in body and absent_path(body.decode("utf-8")),
                "RESULT_VIEW_WRONG_PAIR")
        # The only reader already captured the fixture. Removing that same
        # public path until after stop distinguishes snapshot from reread.
        file.rename(parked)
        try:
            ui.need(not file.exists() and not missing.exists() and not list(cwd.iterdir()),
                    "RESULT_VIEW_SNAPSHOT_PRECONDITION")
            driver.call("POST", driver.element("#code") + "/value", {"text": code})
            driver.click("pair", "配对")
            text = driver.text("body")
            ui.need(absent_path(text) and driver.element("#task-result-review")
                    and driver.text("#review-task") == oracle.TASK
                    and driver.prop("#review-diff", "textContent") == oracle.DIFF
                    and driver.text("#review-pin") == "MATCH" and driver.text("#review-sha256") == PIN
                    and "UNVERIFIED" in driver.text("#review-origin")
                    and "来源未认证" in driver.text("#review-origin")
                    and "未发布" in driver.text("#review-release"), "RESULT_VIEW_VISIBLE_BINDING")
            rows = []
            for i in range(2):
                row = tuple(driver.text(f"#review-case-{i} td:nth-child({n})") for n in range(1, 7))
                rows.append(row)
            ui.need(tuple(rows) == ROWS, "RESULT_VIEW_ORDERED_ROWS")
            forms = driver.call("POST", "/elements", {"using": "css selector", "value": "form"})
            ui.need(len(forms) == 1 and driver.prop("form", "action").endswith("/stop")
                    and not driver.call("POST", "/elements",
                                        {"using": "css selector", "value": "input[type=file]"}),
                    "RESULT_VIEW_STOP_ONLY")
            for route, values in (("/approve", {"nonce": "0"*48}), ("/pair", {"code": code})):
                denied, markup = ui.fetch_markup(url, route, 403, values)
                ui.need(b"HOLD" in denied and not markup.forms and pin.encode() not in denied
                        and oracle.TASK.encode() not in denied and absent_path(denied.decode("utf-8")),
                        "RESULT_VIEW_ROUTE_REFUSED")
            driver.click("stop", "停止")
            stop = driver.text("body")
            ui.need("已停止" in stop and pin not in stop and oracle.TASK not in stop
                    and absent_path(stop), "RESULT_VIEW_STOP")
            ui.closed(child, url, 0)
        finally:
            parked.rename(file)
    ui.need(not list(cwd.iterdir()) and not missing.exists() and old == ui.stamp(retired)
            and original == ui.stamp(file.parent) and file.read_bytes() == raw,
            "RESULT_VIEW_NO_PROJECT_OR_FILE_DRIFT")
    checks = _negative(ui, launch, cwd, file, pin, raw)
    expiry_dir = cwd.parent / "view-expiry"
    expiry_dir.mkdir()
    with ui.workspace(launch, expiry_dir, review=(file, pin)) as (expired, expiry_url, _):
        start = monotonic()
        ui.need(expired.wait(timeout=75) == 2 and monotonic() - start >= 20,
                "RESULT_VIEW_IDLE_PAIRING_EXPIRY")
        ui.closed(expired, expiry_url, 2)
    ui.need(not list(expiry_dir.iterdir()) and not missing.exists() and old == ui.stamp(retired)
            and original == ui.stamp(file.parent), "RESULT_VIEW_EXPIRY_DRIFT")
    evidence.update(status="INSTALLED_RESULT_VIEW_PASS", sender_stopped_original_path_absent=True,
                    unattended_pairing_expired_and_listener_closed=True,
                    pin="MATCH", origin="UNVERIFIED", raw_bytes=len(raw), result_sha256=pin,
                    ordered_rows=[list(row) for row in rows], result_path_parked_during_pair_and_stop=True,
                    no_project_or_file_effect=True, denied_no_result_disclosure=True,
                    receiver_launch_refusals=checks, release=False, formal_acceptance=False)
