"""047 installed first-use witness; all directories and records are synthetic."""
import csv
from pathlib import Path
import os
import re
import stat
import subprocess
import sys

import check_personal_cloud_pinned_data as bounded
import check_personal_cloud_workspace_half as half

_HOLD = b"FIRST_TASK_WORKDIR_HOLD"
_AUDIT = """
import runpy, sys
sys.argv = sys.argv[1:]
seen = []
def watch(event, args):
    if event in ("socket.bind", "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"):
        seen.append(event)
        raise AssertionError("unexpected invalid first-task action")
sys.addaudithook(watch)
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    if seen:
        raise AssertionError("invalid first-task attempted bind or spawn")
"""


def _windows(ui, args, cwd):
    tool = Path(os.environ["SystemRoot"]) / "System32" / args[0]
    result = subprocess.run([str(tool), *args[1:]], cwd=cwd,
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=False)
    ui.need(result.returncode == 0, "FIRST_TASK_SYNTHETIC_FIXTURE_TOOL")
    return result.stdout


def _sid(ui, cwd):
    raw = _windows(ui, ["whoami.exe", "/user", "/fo", "CSV", "/nh"], cwd)
    rows = list(csv.reader(raw.decode("oem").strip().splitlines()))
    ui.need(len(rows) == 1 and len(rows[0]) == 2 and re.fullmatch(r"S-1-5-21(?:-[0-9]+){4}", rows[0][1]),
            "FIRST_TASK_FIXTURE_SID")
    return rows[0][1]


def _private(ui, path, sid):
    path.mkdir()
    # Only alter these empty, witness-owned directories.
    _windows(ui, ["icacls.exe", str(path), "/grant:r", "*" + sid + ":(OI)(CI)F",
                  "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"], path.parent)
    _windows(ui, ["icacls.exe", str(path), "/inheritance:r"], path.parent)
    ui.need(not list(path.iterdir()), "FIRST_TASK_ACL_SETUP_WRITES")


def verify(ui, driver, installed, parent, modules, report, *, keep_072=False):
    report["phase"] = "FIRST_TASK_SETUP"
    root = parent / "first-047"
    root.mkdir()
    launch = installed / "preview" / "launch.py"
    caller = root / "caller"
    caller.mkdir()
    (caller / "unselected.txt").write_bytes(b"untouched synthetic caller sibling\n")
    sid = _sid(ui, caller)
    selected = root / "selected"
    _private(ui, selected, sid)
    broad = root / "broad"
    _private(ui, broad, sid)
    _windows(ui, ["icacls.exe", str(broad), "/grant:r", "*S-1-5-11:(RX)"], root)
    full = root / "not-empty"
    _private(ui, full, sid)
    (full / "marker.txt").write_bytes(b"known synthetic marker\n")
    checkout = root / "checkout"
    checkout.mkdir()
    (checkout / ".git").mkdir()
    checkout_child = checkout / "chosen"
    _private(ui, checkout_child, sid)
    absence = root / "missing"
    reparse = root / "alias"
    _windows(ui, ["cmd.exe", "/d", "/c", "mklink", "/J", reparse.name, selected.name], root)
    ui.need(reparse.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "FIRST_TASK_EXPECTED_JUNCTION")
    startup = ["--workdir", str(selected)]
    env = {k:v for k,v in os.environ.items() if k.upper() in ui.RUNTIME}
    negative = []
    report["phase"] = "FIRST_TASK_REFUSALS"
    original_process_cwd = Path.cwd()
    try:
        for label, tokens in (
            ("missing_option", []), ("duplicate_option", startup + startup),
            ("relative", ["--workdir", selected.name]),
            ("missing_directory", ["--workdir", str(absence)]),
            ("mixed_mode", startup + ["--half"]),
            ("not_empty", ["--workdir", str(full)]),
            ("non_private_dacl", ["--workdir", str(broad)]),
            ("checkout_ancestor", ["--workdir", str(checkout_child)]),
            ("reparse_leaf", ["--workdir", str(reparse)]),
            ("installation", ["--workdir", str(installed)]),
            ("installation_parent", ["--workdir", str(installed.parent)]),
            ("installation_child", ["--workdir", str(launch.parent)]),
        ):
            before = {v:ui.stamp(v) for v in (caller, selected, broad, full, checkout, installed)}
            names = {v.name for v in root.iterdir()}
            for prefix in ([], ["-c", _AUDIT]):
                proc = subprocess.run([sys.executable, "-I", "-B", "-S", *prefix, str(launch),
                                       "first-task", *tokens], cwd=caller, env=env,
                                      stdin=subprocess.DEVNULL, capture_output=True,
                                      timeout=15, check=False)
                ui.need(proc.returncode == 2 and proc.stdout == b"" and proc.stderr.strip() == _HOLD,
                        "FIRST_TASK_REJECT_" + label.upper())
                ui.need(before == {v:ui.stamp(v) for v in before} and not absence.exists()
                        and names == {v.name for v in root.iterdir()}, "FIRST_TASK_WRITE_" + label.upper())
            negative.append(label)
    finally:
        reparse.rmdir()
    report["phase"] = "FIRST_TASK_WRONG_CONFIRMATION"
    rejected = root / "wrong-confirm"
    _private(ui, rejected, sid)
    with ui.workspace(launch, rejected, half=True, pinned_data=True,
                      first_launch_cwd=caller) as (child, url, code):
        isolated, = rejected.glob("df24-*")
        _, pair = ui.fetch_markup(url, "/pair", 200, {"code":code})
        _, prepared = ui.fetch_markup(url, "/approve", 200, {"nonce":pair.nonces["/approve"]})
        _, plan = ui.fetch_markup(url, "/preview", 200, {"nonce":prepared.nonces["/preview"]})
        frozen = ui.stamp(isolated)
        body, end = ui.fetch_markup(url, "/apply", 403,
                                    {"nonce":plan.nonces["/apply"], "digest":"0" * 64})
        ui.need(b"HOLD" in body and not end.forms, "FIRST_TASK_WRONG_APPLY_REPLY")
        ui.closed(child, url, 2)
        half._empty(ui, isolated)
        # Existing hold handling may change its own authority state, never the
        # staged source/work, preview or transaction contents.
        def staged(stamp):
            return {k:v for k,v in stamp.items() if k.parts[0] in {"source", "work", "evidence", "transactions"}}
        ui.need(staged(frozen) == staged(ui.stamp(isolated)), "FIRST_TASK_WRONG_APPLY_DRIFT")
    untouched = {v:ui.stamp(v) for v in (caller, broad, full, checkout, rejected, installed)}
    observed = {"pinned_data": {"status": "HOLD"}}
    report["phase"] = "FIRST_TASK_BROWSER"
    try:
        half._visit(ui, driver, launch, selected, modules, observed,
                    cancel=False, bounded=bounded, first_launch_cwd=caller)
    except Exception:
        report["phase"] = "FIRST_" + observed.get("phase", "BROWSER")
        raise
    work, = selected.glob("df24-*")
    ui.need(set(selected.iterdir()) == {work}
            and untouched == {v:ui.stamp(v) for v in untouched}
            and Path.cwd() == original_process_cwd and not absence.exists(),
            "FIRST_TASK_OUTSIDE_TARGET_CHANGED")
    data = observed["pinned_data"]
    ui.need(data["initial_isolation_directory_only_in_selected_root"]
            and data["pre_snapshot_no_source_work_preview_or_transaction"]
            and data["snapshot_only_after_explicit_approval"]
            and data["distinct_stage_nonces"] == 2 and data["visible_verdict"]
            and data["no_result_by_default"], "FIRST_TASK_STAGES")
    report["first_047"] = dict(
        status="INSTALLED_FIRST_TASK_PASS_047", explicit_existing_private_directory=True,
        caller_cwd_distinct_and_unchanged=True, original_and_neighbor_bytes_unchanged=True,
        initial_isolation_directory_only=True, no_preapproval_snapshot_or_transaction=True,
        approved_snapshot_precedes_preview=True, two_current_confirmations=True,
        unpaired_verdict_not_disclosed=True, installed_fresh_read_only_result=True,
        browser_stop_closed_listener=True, denied_inputs=negative, no_observed_bind_or_spawn_on_denial=True,
        wrong_current_confirmation_rejected=True,
        observed_initial_entries=data["observed_initial_entries"],
        observed_approved_entries=data["observed_approved_entries"],
        baseline=data["baseline"]["results"], candidate=data["candidate"]["results"],
        full_system_telemetry=False, formal_acceptance=False, release=False)

    if keep_072:
        class ACLRefusal(bounded.Retention064):
            def keep(self, ui, driver, home, url, approval_nonces):
                nonce = driver.prop(bounded.SELECTOR_064, "value")
                ui.need(nonce not in approval_nonces and
                        re.fullmatch("[0-9a-f]{48}", nonce)
                        and not (home / bounded.LEAF_064).exists(), "FIRST_KEEP_072_DRIFT_PRE")
                # Introduce then remove a broad ACE on the witness-created
                # synthetic parent only; product must never repair ACLs.
                _windows(ui, ["icacls.exe", str(home.parent), "/grant:r", "*S-1-5-11:(RX)"], root)
                try:
                    driver.click("retain-result", "本地留存这次结果")
                    ui.need(driver.text("#retention") == "FAILED"
                            and not (home / bounded.LEAF_064).exists()
                            and not driver.call("POST", "/elements", {"using":"css selector",
                                     "value":"#retain-result,#result-path,#result-sha256"}),
                            "FIRST_KEEP_072_DRIFT_REFUSED")
                finally:
                    _windows(ui, ["icacls.exe", str(home.parent), "/remove:g", "*S-1-5-11"], root)
                return b""

            def after(self, ui, launcher, cwd, home, raw, left, right):
                ui.need(raw == b"" and not (home / bounded.LEAF_064).exists(),
                        "FIRST_KEEP_072_DRIFT_NO_LEAF")
                self.data["parent_acl_drift_refused"] = True

        drift = root / "acl-drift-072"
        _private(ui, drift, sid)
        denied = {}
        half._visit(ui, driver, launch, drift, modules,
                    {"pinned_keep_064": denied}, cancel=False, bounded=bounded,
                    first_launch_cwd=caller, retention=ACLRefusal(denied))
        ui.need(denied.get("parent_acl_drift_refused") is True, "FIRST_KEEP_072_ACL_WITNESS")

        class Expired(RuntimeError):
            pass

        class ExpiryRefusal(bounded.Retention064):
            def keep(self, ui, driver, home, url, approval_nonces):
                nonce = driver.prop(bounded.SELECTOR_064, "value")
                leaf = home / bounded.LEAF_064
                ui.need(re.fullmatch("[0-9a-f]{48}", nonce)
                        and nonce not in approval_nonces and not leaf.exists(),
                        "FIRST_KEEP_072_EXPIRY_PRE")
                process.wait(timeout=75)
                ui.closed(process, url, 2)
                ui.need(not leaf.exists(), "FIRST_KEEP_072_EXPIRY_NO_LEAF")
                raise Expired()

        # Capture the real inherited spawned process, not a clock/TTY mock.
        from contextlib import contextmanager
        original_workspace = ui.workspace

        @contextmanager
        def observed_workspace(*args, **kwargs):
            nonlocal process
            with original_workspace(*args, **kwargs) as launch_receipt:
                process = launch_receipt[0]
                yield launch_receipt

        expired = root / "expired-072"
        _private(ui, expired, sid)
        process = None
        ui.workspace = observed_workspace
        try:
            try:
                half._visit(ui, driver, launch, expired, modules,
                            {"pinned_keep_064": {}}, cancel=False, bounded=bounded,
                            first_launch_cwd=caller, retention=ExpiryRefusal({}))
            except Expired:
                pass
            else:
                ui.need(False, "FIRST_KEEP_072_EXPIRY_UNOBSERVED")
        finally:
            ui.workspace = original_workspace

        chosen = root / "keep-072"
        _private(ui, chosen, sid)
        before = {v:ui.stamp(v) for v in (caller, selected, rejected, installed)}
        report["phase"] = "FIRST_KEEP_072"
        saved = {}
        keep = bounded.Retention064(saved)
        half._visit(ui, driver, launch, chosen, modules,
                    {"pinned_keep_064": saved}, cancel=False, bounded=bounded,
                    first_launch_cwd=caller, retention=keep)
        ui.need(before == {v:ui.stamp(v) for v in before}
                and Path.cwd() == original_process_cwd
                and saved["pinned_browser_snapshot_review_069"]["no_file_or_project_drift"]
                and saved["original_path_absent"] and saved["positive_browser_click"]
                and data["no_result_by_default"], "FIRST_KEEP_072_SCOPE")
        report["first_keep_072"] = dict(saved, status="INSTALLED_FIRST_TASK_KEEP_072_PASS",
                                        no_click_no_file=True, same_047_startup=True,
                                        parent_acl_drift_refused=True, expired_listener_no_leaf=True)
