"""Windows hosted test subprocess. Executes only the digest-pinned synthetic fixture."""
import csv
import ctypes
from ctypes import wintypes
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

ADMIN_SID = "S-1-5-32-544"
USERS_SID = "S-1-5-32-545"
EXPECTED_PACKAGE = "distillflow-personal-cloud@0.79.0"


def need(ok, code):
    if not ok:
        raise RuntimeError(code)


def run(argv, cwd, *, timeout=90):
    return subprocess.run(
        list(map(str, argv)), cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
        encoding="utf-8", errors="replace", timeout=timeout, check=False,
    )


def python(script, *args, cwd):
    return run([sys.executable, "-I", "-B", "-S", script, *args], cwd)


def elevation_flag():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    advapi.OpenProcessToken.argtypes = (
        wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE),
    )
    advapi.OpenProcessToken.restype = wintypes.BOOL
    advapi.GetTokenInformation.argtypes = (
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    )
    advapi.GetTokenInformation.restype = wintypes.BOOL
    token = wintypes.HANDLE()
    need(advapi.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)),
         "OPEN_PROCESS_TOKEN_FAILED")
    try:
        flag, written = wintypes.DWORD(), wintypes.DWORD()
        need(advapi.GetTokenInformation(token, 20, ctypes.byref(flag), ctypes.sizeof(flag),
                                        ctypes.byref(written)) and written.value == ctypes.sizeof(flag),
             "TOKEN_ELEVATION_QUERY_FAILED")
        return flag.value
    finally:
        kernel.CloseHandle(token)


def whoami(kind, cwd):
    path = Path(os.environ["SystemRoot"]) / "System32" / "whoami.exe"
    result = run([path, kind, "/fo", "csv", "/nh"], cwd)
    need(result.returncode == 0, "WHOAMI_QUERY_FAILED")
    # Ignore translated account/group names and group flags. A deny-only
    # Administrators SID still appears and must be rejected.
    return {cell for row in csv.reader(result.stdout.splitlines()) for cell in row
            if re.fullmatch(r"S-1-\d+(?:-\d+)+", cell)}


def reply(result, stage, expected):
    need(result.returncode == 0, stage + "_FAILED")
    out = json.loads(result.stdout)
    need(out["status"] == expected, stage + "_STATUS_INVALID")
    return out


def main(evidence, sid, pin, inputs, scratch, commit, kit_args):
    need(sys.platform == "win32" and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode, "REQUIRES_ISOLATED_WINDOWS")
    need(re.fullmatch(r"S-1-5-21(?:-\d+){4}", sid) and re.fullmatch(r"[a-f0-9]{64}", pin),
         "UNEXPECTED_FIXTURE_ARGUMENTS")
    evidence["phase"] = "windows-token"
    actual = whoami("/user", scratch)
    groups = whoami("/groups", scratch)
    evidence["token"] = {
        "sid_matches_ephemeral_account": actual == {sid},
        "builtin_users_sid_present": USERS_SID in groups,
        "builtin_administrators_sid_present": ADMIN_SID in groups,
        "token_elevation": elevation_flag(),
        "is_user_an_admin": bool(ctypes.windll.shell32.IsUserAnAdmin()),
    }
    need(evidence["token"] == {
        "sid_matches_ephemeral_account": True,
        "builtin_users_sid_present": True,
        "builtin_administrators_sid_present": False,
        "token_elevation": 0,
        "is_user_an_admin": False,
    }, "NOT_ORDINARY_USER_TOKEN")

    baseline_mode = kit_args == ["intent-binding-baseline-022"]
    selected_task_075 = kit_args == ["workspace-selected-task-075"]
    first_keep_072 = kit_args == ["workspace-first-task-keep-072"]
    integer_pilot_074 = selected_task_075 or first_keep_072 or kit_args == ["workspace-integer-pilot-074"]
    retain_pinned_064 = integer_pilot_074 or kit_args == ["workspace-pinned-result-064"]
    first_panel = retain_pinned_064 or kit_args == ["workspace-first-task-047"]
    resume_panel = first_panel or kit_args == ["workspace-resume-recovery-046"]
    review_panel = resume_panel or kit_args == ["workspace-result-view-044"]
    data_panel = review_panel or kit_args == ["workspace-pinned-data-043"]
    shadow_panel = data_panel or kit_args == ["workspace-shadow-040"]
    research_panel = shadow_panel or kit_args == ["workspace-research-032"]
    half_panel = research_panel or kit_args == ["workspace-half-029"]
    bound_panel_081 = kit_args == ["workspace-bound-integer-081"]
    workspace_mode = bound_panel_081 or half_panel or kit_args == ["workspace-preview-024"]
    prebuilt_result = kit_args[-1:] == ["first-result-036"]
    if workspace_mode or prebuilt_result:
        evidence["phase"] = "ephemeral-windows-profile"
        import winreg
        with winreg.OpenKey(winreg.HKEY_USERS, sid):
            evidence["ephemeral_windows_profile_hive_loaded"] = True
    if kit_args and not baseline_mode and not workspace_mode:
        outer_pin, installer_pin, locked_candidate, pwsh, *required_plan = kit_args
        need(required_plan in ([], ["first-plan-019"], ["first-result-036"]), "UNRECOGNIZED_KIT_WITNESS")
        need(all(re.fullmatch(r"[a-f0-9]{64}", p) for p in (outer_pin, installer_pin))
             and re.fullmatch(r"[a-f0-9]{40}", locked_candidate)
             and Path(pwsh).is_absolute() and Path(pwsh).name.lower() == "pwsh.exe",
             "UNEXPECTED_KIT_FIXTURE_ARGUMENTS")
        evidence["phase"] = "ordinary-offline-kit"
        kit_options = [
            pwsh, "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
            inputs / "tools" / "check_personal_cloud_install_kit.ps1",
            inputs / "consumer-kit.zip", outer_pin, pin, installer_pin, scratch,
            sys.executable, locked_candidate,
        ]
        if prebuilt_result:
            need(locked_candidate == "b898165a4e5dff57dbfadcb7b02375e7522072b8", "UNEXPECTED_KIT_PRODUCT")
            kit_options.extend(("-FirstResultWitness", str(inputs / "tools" / "check_personal_cloud_workspace_preview.py")))
        elif required_plan:
            kit_options.append(inputs / "tools" / "check_personal_cloud_kit_first_plan.py")
        attempt = run(kit_options, scratch, timeout=240 if prebuilt_result else 90)
        if required_plan and attempt.returncode != 0 and 0 < len(attempt.stdout) < 4000:
            try:
                category = json.loads(attempt.stdout).get("reason")
            except (ValueError, AttributeError):
                category = None
            if isinstance(category, str):
                if prebuilt_result and re.fullmatch(r"(?:FIRST_RESULT|WORKSPACE)_[A-Z_0-9]{3,78}", category):
                    evidence["first_result_failure_category"] = category
                elif re.fullmatch(r"FIRST_PLAN_[A-Z_0-9]{3,62}", category):
                    evidence["first_plan_failure_category"] = category
        evidence["install_kit"] = reply(attempt, "OFFLINE_INSTALL_KIT", "INSTALLED_W14_OFFLINE_INSTALL_KIT_PASS")
        if prebuilt_result:
            first = evidence["install_kit"].pop("first_result")
            evidence["workspace"] = first
            need(first["status"] == "INSTALLED_W12_BROWSER_PREVIEW_PASS"
                 and first["candidate_commit"] == locked_candidate and first["bundle_sha256"] == pin
                 and first["package"] == EXPECTED_PACKAGE
                 and first["handoff"]["status"] == "INSTALLED_WINDOWS_TASK_RESULT_PASS", "KIT_FIRST_RESULT_NOT_RETURNED")
        elif required_plan:
            first = evidence["install_kit"].get("first_plan", {})
            need(first.get("status") == "INSTALLED_W14_OFFLINE_KIT_FIRST_PLAN_PASS"
                 and first["candidate_commit"] == locked_candidate and first["bundle_sha256"] == pin
                 and first["approved_file_snapshots"] == 2 and first["release"] is False,
                 "FIRST_PLAN_WITNESS_NOT_RETURNED")
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_INSTALL_KIT_PASS"
        return

    evidence["phase"] = "bundle-and-workspace"
    archive = inputs / "preview.zip"
    original = archive.read_bytes()
    need(sha256(original).hexdigest() == pin, "ARCHIVE_DIGEST_MISMATCH")
    install = inputs / "tools" / "bundle_installer.py"
    workspace = scratch / "workspace"
    workspace.mkdir()
    reply(python(install, "init-workspace", workspace, cwd=scratch),
          "INSTALLER_INIT", "WORKSPACE_READY")
    evidence["installer_init"] = True

    evidence["phase"] = "installer-tamper-control"
    tampered = scratch / "tampered.zip"
    tampered.write_bytes(bytes([original[0] ^ 1]) + original[1:])
    refusal = python(install, "install", tampered, "--sha256", pin,
                     "--workspace", workspace, cwd=scratch)
    need(refusal.returncode == 2 and not refusal.stdout and
         json.loads(refusal.stderr) == {"status": "HOLD", "reason": "archive digest or size mismatch"}
         and {p.name for p in workspace.iterdir()} == {".df-workspace-bundles-v1"},
         "TAMPER_CONTROL_FAILED")
    evidence["tamper_rejected_without_publish"] = True

    evidence["phase"] = "installer-publication"
    result = reply(python(install, "install", archive, "--sha256", pin,
                          "--workspace", workspace, cwd=scratch),
                   "INSTALLER_INSTALL", "FILES_INSTALLED_NOT_EXECUTED")
    label = result["workspace_relative_path"]
    need(label == EXPECTED_PACKAGE and result["sha256"] == pin, "INSTALLER_RECEIPT_UNEXPECTED")
    installed = workspace / label
    need(json.loads((installed / "bundle-manifest.json").read_text(encoding="utf-8")) == result,
         "PUBLISHED_RECEIPT_MISMATCH")
    with ZipFile(archive) as z:
        for member in sorted(result["package"]["files"]):
            need((installed / member).read_bytes() == z.read(member), "INSTALLED_BODY_MISMATCH")
    evidence["installer_published"] = True
    witness_082 = inputs / "tools" / "check_personal_cloud_task_bound_verdict_readback_082.py"
    if not kit_args and witness_082.is_file():
        evidence["phase"] = "installed-task-bound-verdict-readback-082"
        ran = run([sys.executable, "-I", "-B", "-S", witness_082, installed, scratch],
                  scratch, timeout=170)
        if ran.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: ([A-Z_0-9]{3,90})\\r?$", ran.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|RuntimeError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", ran.stderr)
            evidence["retained_verdict_082_failure"] = category[1] if category else kind[1] if kind else "UNKNOWN"
        report = reply(ran, "RETAINED_VERDICT_READBACK_082", "INSTALLED_TASK_BOUND_VERDICT_READBACK_PASS_082")
        need(not ran.stderr and report["platform"] == "windows" and report["formal_acceptance"] is False
             and archive.read_bytes() == original, "RETAINED_VERDICT_READBACK_082_PROOF")
        evidence["retained_verdict_readback_082"] = report
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_INSTALL_PASS"
        return
    witness_083 = inputs / "tools" / "check_personal_cloud_w08_w09_bound_receive_083.py"
    if not kit_args and witness_083.is_file():
        evidence["phase"] = "installed-w08-w09-bound-receive-083"
        ran = run([sys.executable, "-I", "-B", "-S", witness_083, installed, scratch],
                  scratch, timeout=170)
        if ran.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: ([A-Z_0-9]{3,90})\\r?$", ran.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|RuntimeError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", ran.stderr)
            evidence["bound_receive_083_failure"] = category[1] if category else kind[1] if kind else "UNKNOWN"
        report = reply(ran, "BOUND_RECEIVE_083", "INSTALLED_W08_W09_BOUND_RECEIVE_PASS_083")
        need(not ran.stderr and report["platform"] == "windows" and report["formal_acceptance"] is False
             and archive.read_bytes() == original, "BOUND_RECEIVE_083_PROOF")
        evidence["bound_receive_083"] = report
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_INSTALL_PASS"
        return
    witness_084 = inputs / "tools" / "check_personal_cloud_task_pipe_084.py"
    if not kit_args and witness_084.is_file():
        evidence["phase"] = "installed-explicit-task-pipe-084"
        ran = run([sys.executable, "-I", "-B", "-S", witness_084, installed, scratch],
                  scratch, timeout=170)
        if ran.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: ([A-Z_0-9]{3,90})\\r?$", ran.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|RuntimeError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", ran.stderr)
            evidence["task_pipe_084_failure"] = category[1] if category else kind[1] if kind else "UNKNOWN"
        report = reply(ran, "TASK_PIPE_084", "INSTALLED_EXPLICIT_TASK_PIPE_PASS_084")
        need(not ran.stderr and report["platform"] == "windows" and report["formal_acceptance"] is False
             and archive.read_bytes() == original, "TASK_PIPE_084_PROOF")
        evidence["task_pipe_084"] = report
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_INSTALL_PASS"
        return
    witness_092 = inputs / "tools" / "check_personal_cloud_bound_mismatch_continuation_092.py"
    if not kit_args and witness_092.is_file():
        evidence["phase"] = "install-exact-091-contrast"
        archive_091 = inputs / "df-historical-bound-mismatch-091.zip"
        pin_091 = "11e85126970f0d2844f42d9b68e815f31be788365146e242420a55ed04bd977e"
        raw_091 = archive_091.read_bytes()
        need(len(raw_091) == 1083885 and sha256(raw_091).hexdigest() == pin_091, "ARCHIVE_091_MISMATCH")
        old_workspace = scratch / "workspace-091"
        old_workspace.mkdir()
        reply(python(install, "init-workspace", old_workspace, cwd=scratch),
              "INSTALLER_INIT_091", "WORKSPACE_READY")
        old_result = reply(python(install, "install", archive_091, "--sha256", pin_091,
                                  "--workspace", old_workspace, cwd=scratch),
                           "INSTALLER_INSTALL_091", "FILES_INSTALLED_NOT_EXECUTED")
        old_label = "distillflow-personal-cloud@0.77.0"
        need(old_result["workspace_relative_path"] == old_label
             and old_result["sha256"] == pin_091, "INSTALLER_PROOF_091")
        evidence["phase"] = "installed-bound-mismatch-continuation-092"
        continued = run([sys.executable, "-I", "-B", "-S", witness_092,
                         installed, old_workspace / old_label, scratch], scratch, timeout=230)
        if continued.returncode != 0:
            category = re.search(r"(?m)^(?:AssertionError|RuntimeError): ([A-Z_0-9]{3,90})\r?$", continued.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", continued.stderr)
            evidence["bound_mismatch_092_failure"] = category[1] if category else kind[1] if kind else "UNKNOWN"
        observed = reply(continued, "BOUND_MISMATCH_092", "INSTALLED_BOUND_MISMATCH_CONTINUATION_092_PASS")
        need(not continued.stderr and observed["platform"] == "windows"
             and observed["formal_acceptance"] is False
             and re.fullmatch(r"[a-f0-9]{64}", observed.get("continuation_sha256", ""))
             and archive.read_bytes() == original and archive_091.read_bytes() == raw_091,
             "BOUND_MISMATCH_092_PROOF")
        evidence["bound_mismatch_092"] = observed
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_INSTALL_PASS"
        return
    witness_093 = inputs / "tools" / "check_personal_cloud_draft_bound_verification_093.py"
    if not kit_args and witness_093.is_file():
        evidence["phase"] = "install-exact-092-contrast"
        archive_092 = inputs / "df-historical-draft-bound-092.zip"
        pin_092 = "71fb483960e4934159517517833ab47f07745e90033981f8c61843f04ea150cc"
        raw_092 = archive_092.read_bytes()
        need(len(raw_092) == 1088141 and sha256(raw_092).hexdigest() == pin_092, "ARCHIVE_092_MISMATCH")
        old_workspace = scratch / "workspace-092"
        old_workspace.mkdir()
        reply(python(install, "init-workspace", old_workspace, cwd=scratch),
              "INSTALLER_INIT_092", "WORKSPACE_READY")
        old_result = reply(python(install, "install", archive_092, "--sha256", pin_092,
                                  "--workspace", old_workspace, cwd=scratch),
                           "INSTALLER_INSTALL_092", "FILES_INSTALLED_NOT_EXECUTED")
        old_label = "distillflow-personal-cloud@0.78.0"
        need(old_result["workspace_relative_path"] == old_label
             and old_result["sha256"] == pin_092, "INSTALLER_PROOF_092")
        evidence["phase"] = "installed-draft-bound-verification-093"
        continued = run([sys.executable, "-I", "-B", "-S", witness_093,
                         installed, old_workspace / old_label, scratch], scratch, timeout=230)
        if continued.returncode != 0:
            category = re.search(r"(?m)^(?:AssertionError|RuntimeError): ([A-Z_0-9]{3,90})\r?$", continued.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", continued.stderr)
            evidence["draft_bound_093_failure"] = category[1] if category else kind[1] if kind else "UNKNOWN"
        observed = reply(continued, "DRAFT_BOUND_093", "INSTALLED_DRAFT_BOUND_VERIFICATION_093_PASS")
        need(not continued.stderr and observed["platform"] == "windows"
             and observed["formal_acceptance"] is False
             and re.fullmatch(r"[a-f0-9]{64}", observed.get("verification_sha256", ""))
             and archive.read_bytes() == original and archive_092.read_bytes() == raw_092,
             "DRAFT_BOUND_093_PROOF")
        evidence["draft_bound_093"] = {key: observed[key] for key in
                                       ("status", "platform", "formal_acceptance", "verification_sha256")}
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_INSTALL_PASS"
        return
    witness_085 = inputs / "tools" / "check_personal_cloud_pipe_revision_review_085.py"
    witness_087 = inputs / "tools" / "check_personal_cloud_pipe_use_reviewed_draft_087.py"
    if not kit_args and witness_085.is_file():
        installed_085 = installed
        if witness_087.is_file():
            evidence["phase"] = "install-exact-085-contrast"
            archive_085 = inputs / "df-historical-pipe-review-085.zip"
            pin_085 = "6074bdcc3beabb824a7274d55d771d0d50720645c8328303cac654d80f16d7d8"
            raw_085 = archive_085.read_bytes()
            need(len(raw_085) == 1081558 and sha256(raw_085).hexdigest() == pin_085, "ARCHIVE_085_MISMATCH")
            old_workspace = scratch / "workspace-085"
            old_workspace.mkdir()
            reply(python(install, "init-workspace", old_workspace, cwd=scratch),
                  "INSTALLER_INIT_085", "WORKSPACE_READY")
            old_result = reply(python(install, "install", archive_085, "--sha256", pin_085,
                                      "--workspace", old_workspace, cwd=scratch),
                               "INSTALLER_INSTALL_085", "FILES_INSTALLED_NOT_EXECUTED")
            old_label = "distillflow-personal-cloud@0.75.0"
            need(old_result["workspace_relative_path"] == old_label
                 and old_result["sha256"] == pin_085, "INSTALLER_PROOF_085")
            installed_085 = old_workspace / old_label
        evidence["phase"] = "installed-pipe-draft-review-085"
        ran = run([sys.executable, "-I", "-B", "-S", witness_085, installed_085, scratch],
                  scratch, timeout=170)
        if ran.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: ([A-Z_0-9]{3,90})\\r?$", ran.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|RuntimeError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", ran.stderr)
            evidence["pipe_review_085_failure"] = category[1] if category else kind[1] if kind else "UNKNOWN"
        report = reply(ran, "PIPE_REVIEW_085", "INSTALLED_PIPE_DRAFT_REVISION_REVIEW_PASS_085")
        need(not ran.stderr and report["platform"] == "windows" and report["formal_acceptance"] is False
             and archive.read_bytes() == original, "PIPE_REVIEW_085_PROOF")
        evidence["pipe_review_085"] = report
        if witness_087.is_file():
            evidence["phase"] = "installed-pipe-use-reviewed-draft-087"
            adopted = run([sys.executable, "-I", "-B", "-S", witness_087, installed, installed_085, scratch],
                          scratch, timeout=170)
            if adopted.returncode != 0:
                category = re.search(r"(?m)^(?:AssertionError|RuntimeError): ([A-Z_0-9]{3,90})\r?$", adopted.stderr)
                evidence["pipe_use_reviewed_087_failure"] = category[1] if category else "UNKNOWN"
            proof_087 = reply(adopted, "PIPE_USE_REVIEWED_087", "INSTALLED_PIPE_USE_REVIEWED_DRAFT_PASS_087")
            need(not adopted.stderr and proof_087["platform"] == "windows"
                 and proof_087["formal_acceptance"] is False and archive.read_bytes() == original
                 and archive_085.read_bytes() == raw_085, "PIPE_USE_REVIEWED_087_PROOF")
            evidence["pipe_use_reviewed_087"] = proof_087
        witness_091 = inputs / "tools" / "check_personal_cloud_task_only_draft_resume_091.py"
        if witness_091.is_file():
            evidence["phase"] = "install-exact-087-contrast"
            archive_087 = inputs / "df-historical-pipe-review-087.zip"
            pin_087 = "af1654425f812eda67b865311f38d35447fec4596537a805d9bd91a4c56993c8"
            raw_087 = archive_087.read_bytes()
            need(len(raw_087) == 1082483 and sha256(raw_087).hexdigest() == pin_087, "ARCHIVE_087_MISMATCH")
            old_workspace = scratch / "workspace-087"
            old_workspace.mkdir()
            reply(python(install, "init-workspace", old_workspace, cwd=scratch),
                  "INSTALLER_INIT_087", "WORKSPACE_READY")
            old_result = reply(python(install, "install", archive_087, "--sha256", pin_087,
                                      "--workspace", old_workspace, cwd=scratch),
                               "INSTALLER_INSTALL_087", "FILES_INSTALLED_NOT_EXECUTED")
            old_label = "distillflow-personal-cloud@0.76.0"
            need(old_result["workspace_relative_path"] == old_label
                 and old_result["sha256"] == pin_087, "INSTALLER_PROOF_087")
            evidence["phase"] = "installed-task-only-draft-resume-091"
            resumed = run([sys.executable, "-I", "-B", "-S", witness_091,
                           installed, old_workspace / old_label, scratch], scratch, timeout=170)
            if resumed.returncode != 0:
                category = re.search(r"(?m)^(?:AssertionError|RuntimeError): ([A-Z_0-9]{3,90})\r?$", resumed.stderr)
                evidence["task_only_draft_resume_091_failure"] = category[1] if category else "UNKNOWN"
            proof_091 = reply(resumed, "TASK_ONLY_DRAFT_RESUME_091", "INSTALLED_TASK_ONLY_DRAFT_RESUME_091_PASS")
            need(not resumed.stderr and proof_091["platform"] == "windows"
                 and proof_091["formal_acceptance"] is False and archive.read_bytes() == original
                 and archive_087.read_bytes() == raw_087, "TASK_ONLY_DRAFT_RESUME_091_PROOF")
            evidence["task_only_draft_resume_091"] = proof_091
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_INSTALL_PASS"
        return
    if bound_panel_081:
        evidence["phase"] = "installed-w12-task-bound-integer-view-081"
        ran = run([sys.executable, "-I", "-B", "-S", inputs / "tools" / "check_personal_cloud_task_bound_integer_view_081.py",
                   "--windows", installed, scratch], scratch, timeout=360)
        if ran.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: ([A-Z_0-9]{3,90})\\r?$", ran.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|RuntimeError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", ran.stderr)
            evidence["workspace_081_failure"] = category[1] if category else kind[1] if kind else "UNKNOWN"
        report = reply(ran, "WORKSPACE_TASK_BOUND_INTEGER_VIEW_081", "INSTALLED_TASK_BOUND_INTEGER_VIEW_PASS_081")
        need(not ran.stderr and report["platform"] == "windows" and report["formal_acceptance"] is False
             and archive.read_bytes() == original, "WORKSPACE_TASK_BOUND_INTEGER_VIEW_081_PROOF")
        evidence["workspace"] = dict(report, candidate_commit=commit, bundle_sha256=pin)
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_WORKSPACE_PASS"
        return
    if baseline_mode:
        evidence["phase"] = "installed-w06-intent-binding-baseline"
        run_baseline = python(inputs / "tools" / "check_personal_cloud_intent_binding_baseline.py", installed,
                              scratch, "ae8fa1f5bcb623718e623f31e23ec93d4f8494ed", pin, cwd=scratch)
        if run_baseline.returncode != 0:
            try:
                baseline_reason = json.loads(run_baseline.stdout)["reason"]
            except (TypeError, KeyError, ValueError):
                baseline_reason = ""
            if isinstance(baseline_reason, str) and re.fullmatch(r"BASELINE_INTENT_[A-Z_0-9]{3,72}", baseline_reason):
                evidence["intent_binding_baseline_failure_category"] = baseline_reason
        evidence["intent_binding_baseline"] = reply(
            run_baseline, "INSTALLED_INTENT_BINDING_BASELINE", "INSTALLED_W06_EDIT_INTENT_BASELINE_CONFIRMED")
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_BASELINE_PASS"
        return

    occurrence_marker = inputs / "fixture-occurrence-065.mode"
    if occurrence_marker.exists():
        need(not workspace_mode and occurrence_marker.read_bytes() == b"fixed-065",
             "OCCURRENCE_065_MODE")
        evidence["phase"] = "installed-fixture-occurrence-065"
        active = python(inputs / "tools" / "check_personal_cloud_fixture_occurrence_065.py",
                        installed, scratch, cwd=scratch)
        if active.returncode != 0:
            code = re.search(r"(?m)^RuntimeError: (OCCURRENCE_065_[A-Z_0-9]{3,75})$",
                             active.stderr or "")
            evidence["occurrence_065_category"] = (
                code[1] if code else "OCCURRENCE_065_UNCLASSIFIED")
        evidence["occurrence_065"] = reply(active, "INSTALLED_FIXTURE_OCCURRENCE_065",
                                          "INSTALLED_FIXTURE_OCCURRENCE_PASS_065")
    reviewed_draft = inputs / "tools" / "check_personal_cloud_use_reviewed_draft_063.py"
    if reviewed_draft.is_file():
        evidence["phase"] = "installed-explicit-reviewed-draft-063"
        goal_archive = inputs / "historical-goal-review.zip"
        goal_args = (goal_archive,) if goal_archive.is_file() else ()
        result_063 = python(reviewed_draft, installed, scratch, inputs / "historical-reviewed-draft.zip",
                            install, *goal_args, cwd=scratch)
        if result_063.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: (REVIEWED_063_[A-Z_0-9]{3,75})$", result_063.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", result_063.stderr)
            evidence["reviewed_draft_063_failure"] = (category[1] if category else
                "REVIEWED_063_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN"))
        evidence["reviewed_draft_063"] = reply(result_063, "REVIEWED_DRAFT_063",
                                             "INSTALLED_USE_REVIEWED_DRAFT_PASS_063")
        if goal_args:
            need(evidence["reviewed_draft_063"]["goal_change_070"]["native_unsent_bytes_equal"] is True,
                 "REVIEWED_DRAFT_070")
    integer_proposal = inputs / "tools" / "check_personal_cloud_integer_proposal_review_061.py"
    if integer_proposal.is_file():
        evidence["phase"] = "installed-explicit-integer-proposal-061"
        result_061 = python(integer_proposal, installed, scratch, inputs / "historical-integer-proposal.zip",
                            install, cwd=scratch)
        if result_061.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: (PROPOSAL_061_[A-Z_0-9]{3,75})$", result_061.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", result_061.stderr)
            evidence["integer_proposal_061_failure"] = (category[1] if category else
                "PROPOSAL_061_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN"))
        evidence["integer_proposal_061"] = reply(result_061, "INTEGER_PROPOSAL_061",
                                             "INSTALLED_INTEGER_PROPOSAL_REVIEW_PASS_061")
    local_reference = inputs / "tools" / "check_personal_cloud_explicit_local_reference_060.py"
    if local_reference.is_file():
        evidence["phase"] = "installed-explicit-local-reference-060"
        result_060 = python(local_reference, installed, scratch, inputs / "historical-local-reference.zip",
                            install, cwd=scratch)
        if result_060.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: (REFERENCE_060_[A-Z_0-9]{3,75})$", result_060.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", result_060.stderr)
            evidence["local_reference_060_failure"] = (category[1] if category else
                "REFERENCE_060_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN"))
        evidence["local_reference_060"] = reply(result_060, "LOCAL_REFERENCE_060",
                                             "INSTALLED_EXPLICIT_LOCAL_REFERENCE_INPUT_PASS_060")
    integer_review = inputs / "tools" / "check_personal_cloud_selected_integer_review_059.py"
    if integer_review.is_file():
        evidence["phase"] = "installed-local-integer-review-059"
        result_059 = python(integer_review, installed, scratch, inputs / "historical-integer-review.zip",
                            install, cwd=scratch)
        if result_059.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: (INTEGER_059_[A-Z_0-9]{3,75})$", result_059.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", result_059.stderr)
            evidence["integer_review_059_failure"] = (category[1] if category else
                "INTEGER_059_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN"))
        evidence["integer_review_059"] = reply(result_059, "INTEGER_REVIEW_059",
                                             "INSTALLED_SELECTED_INTEGER_DATA_REVIEW_PASS_059")
    draft_handoff = inputs / "tools" / "check_personal_cloud_local_draft_handoff_058.py"
    if draft_handoff.is_file():
        evidence["phase"] = "installed-local-draft-handoff-058"
        result_058 = python(draft_handoff, installed, scratch, inputs / "historical-draft-handoff.zip",
                            install, cwd=scratch)
        if result_058.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: (DRAFT_058_[A-Z_0-9]{3,75})$", result_058.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", result_058.stderr)
            evidence["draft_handoff_058_failure"] = (category[1] if category else
                "DRAFT_058_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN"))
        evidence["draft_handoff_058"] = reply(result_058, "DRAFT_HANDOFF_058",
                                             "INSTALLED_LOCAL_DRAFT_HANDOFF_PASS_058")
    task_review = inputs / "tools" / "check_personal_cloud_task_intent_review_057.py"
    if task_review.is_file():
        evidence["phase"] = "installed-task-intent-review-057"
        result_057 = python(task_review, installed, scratch, inputs / "historical-task-review.zip",
                            install, cwd=scratch)
        if result_057.returncode != 0:
            category = re.search(r"(?m)^RuntimeError: (TEXT_057_[A-Z_0-9]{3,75})$", result_057.stderr)
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", result_057.stderr)
            evidence["task_review_057_failure"] = (category[1] if category else
                "TEXT_057_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN"))
        evidence["task_review_057"] = reply(result_057, "TASK_REVIEW_057",
                                             "INSTALLED_TASK_INTENT_CHANGE_REVIEW_PASS_057")
    evidence["phase"] = "installed-native-preview"
    smoke = reply(python(inputs / "tools" / "smoke_personal_cloud_windows.py", "--stage",
                         installed, "--installed", "--install-receipt",
                         installed / "bundle-manifest.json", cwd=scratch),
                  "INSTALLED_LAUNCHER_SMOKE", "NATIVE_WINDOWS_INSTALLED_FLOW_PASS")
    need(smoke["prepare_status"] == "PREPARED" and smoke["preview_status"] == "PREVIEW"
         and smoke["wrong_pin"] == "HOLD_NO_OUTPUT_OR_OVERWRITE"
         and smoke["workspace_installer_exercised"] is True
         and smoke["prepare_refusals"] == ["wrong_digest", "missing_approval", "wrong_length", "used_workspace"]
         and smoke["fixture_unchanged"] is True and archive.read_bytes() == original,
         "NATIVE_PREVIEW_CONTROLS_FAILED")
    input_guard = smoke["preview_single_input_guard"]
    need(input_guard["public_fixed_error"] == "DUPLICATE_PREVIEW_INPUT"
         and len(input_guard["refused_cases"]) == 6, "PREVIEW_SINGLE_INPUT_BOUNDARY_NOT_TESTED")
    evidence["native_synthetic_preview"] = {k: smoke[k] for k in (
        "prepare_status", "preview_status", "manifest_sha256", "artifact_sha256", "request_sha256",
        "prepare_refusals", "wrong_pin", "fixture_unchanged", "preview_single_input_guard",
    )}
    if not workspace_mode:
        evidence["phase"] = "installed-preview-approved-dependency"
        dependency_check = python(inputs / "tools" / "check_personal_cloud_preview_dependency.py",
                                  installed, scratch, cwd=scratch)
        if dependency_check.returncode != 0:
            try:
                dependency_reason = json.loads(dependency_check.stdout)["reason"]
            except (TypeError, KeyError, ValueError):
                dependency_reason = ""
            if isinstance(dependency_reason, str) and re.fullmatch(r"[A-Z][A-Z_0-9]{1,76}", dependency_reason):
                evidence["preview_dependency_failure_category"] = dependency_reason
        evidence["native_synthetic_preview_dependency"] = reply(
            dependency_check, "INSTALLED_PREVIEW_DEPENDENCY", "INSTALLED_W07_EXPLICIT_PREVIEW_DEPENDENCY_PASS")
        evidence["phase"] = "installed-native-transaction"
        trial = python(inputs / "tools" / "check_personal_cloud_half_transaction.py",
                       installed, scratch, commit, pin, cwd=scratch)
        if trial.returncode != 0:
            try:
                reason = json.loads(trial.stdout)["reason"]
            except (TypeError, KeyError, ValueError):
                reason = ""
            if isinstance(reason, str) and re.fullmatch(r"[A-Z_]{4,64}", reason):
                evidence["half_failure_category"] = reason
        half = reply(trial, "INSTALLED_HALF_TRANSACTION",
                     "NATIVE_WINDOWS_INSTALLED_FIXTURE_TRANSACTION_PASS")
        need(half["candidate_commit"] == commit and half["bundle_sha256"] == pin
             and half["release"] is False and half["fresh_recover"] == "VERIFIED"
             and half["decision"]["direct_terminal_effect_calls"] == 0
             and half["decision"]["first_hold_policy_calls"] ==
             {"baseline_contradiction": 1, "candidate_contradiction": 2},
             "HALF_CONSISTENCY_WITNESS_MISSING")
        evidence["native_synthetic_transaction"] = half
        evidence["phase"] = "installed-public-half-dependency-trial"
        required_trial = python(inputs / "tools" / "check_personal_cloud_public_half_dependency.py",
                                installed, scratch, commit, pin, cwd=scratch)
        if required_trial.returncode != 0:
            try:
                trial_reason = json.loads(required_trial.stdout)["reason"]
            except (TypeError, KeyError, ValueError):
                trial_reason = ""
            if isinstance(trial_reason, str) and re.fullmatch(r"[A-Z][A-Z_0-9]{3,79}", trial_reason):
                evidence["public_half_dependency_failure_category"] = trial_reason
        evidence["public_half_dependency_trial"] = reply(
            required_trial, "PUBLIC_HALF_DEPENDENCY_TRIAL", "INSTALLED_PUBLIC_HALF_DEPENDENCY_TRIAL_PASS")
        need(evidence["public_half_dependency_trial"]["prior_fixture_advice"]["status"] ==
             "INSTALLED_SELECTED_PRIOR_FIXTURE_ADVICE_PASS", "INSTALLED_PRIOR_ADVICE_NOT_EXERCISED")
        evidence["phase"] = "installed-rt-review"
        evidence["installed_rt_review"] = reply(
            python(inputs / "tools" / "check_personal_cloud_rt_review.py",
                   installed, scratch, commit, pin, cwd=scratch),
            "INSTALLED_RT_REVIEW", "INSTALLED_RT_REVIEW_PASS")
        need(evidence["installed_rt_review"]["bundle_sha256"] == pin and
             evidence["installed_rt_review"]["ordinary_windows_token_proof"] == "OUTER_INSTALL_HARNESS",
             "INSTALLED_RT_REVIEW_BINDING_FAILED")
        evidence["phase"] = "installed-w08-synthetic"
        evidence["installed_w08_synthetic"] = reply(
            python(inputs / "tools" / "check_personal_cloud_w08.py", installed, scratch, cwd=scratch),
            "INSTALLED_W08_SYNTHETIC", "W08_INSTALLED_SYNTHETIC_PUBLICATION_PASS")
        evidence["phase"] = "installed-w08-restart"
        evidence["installed_w08_restart"] = reply(
            python(inputs / "tools" / "check_personal_cloud_shared_memory_restart.py",
                   "check", installed, commit, pin, scratch, cwd=scratch),
            "INSTALLED_W08_RESTART", "INSTALLED_SYNTHETIC_RESTART_PASS")
        need(evidence["installed_w08_restart"]["bundle_sha256"] == pin
             and evidence["installed_w08_restart"]["candidate_commit"] == commit,
             "INSTALLED_W08_RESTART_BINDING_FAILED")
        evidence["phase"] = "installed-w08-published-context"
        observed = python(inputs / "tools" / "check_personal_cloud_published_context.py",
                          installed, scratch, commit, pin, cwd=scratch)
        need(not observed.stderr, "INSTALLED_PUBLISHED_CONTEXT_STDERR")
        context = json.loads(observed.stdout)
        evidence["installed_context"] = context
        need(observed.returncode == 0 and context["status"] == "INSTALLED_W08_PUBLISHED_CONTEXT_PASS"
             and context["finite_checked"] == "W08_LIVE_VALIDITY_031"
             and context["candidate_commit"] == commit and context["bundle_sha256"] == pin,
             "INSTALLED_PUBLISHED_CONTEXT_BINDING_FAILED")
        evidence["phase"] = "installed-w08-restart-context"
        observed = python(inputs / "tools" / "check_personal_cloud_restart_context.py",
                          installed, scratch, commit, pin, cwd=scratch)
        need(not observed.stderr, "INSTALLED_RESTART_CONTEXT_STDERR")
        context = json.loads(observed.stdout)
        evidence["installed_restart_context"] = context
        need(observed.returncode == 0 and context["status"] == "INSTALLED_W08_RESTART_CONTEXT_PASS"
             and context["candidate_commit"] == commit and context["bundle_sha256"] == pin,
             "INSTALLED_RESTART_CONTEXT_BINDING_FAILED")
        evidence["phase"] = "installed-w09-handoff"
        evidence["installed_w09_handoff"] = reply(
            python(inputs / "tools" / "check_personal_cloud_w09.py", installed, scratch, commit, pin, cwd=scratch),
            "INSTALLED_W09_HANDOFF", "INSTALLED_W09_SYNTHETIC_HANDOFF_PASS")
        need(evidence["installed_w09_handoff"]["fixture_evaluations"] == 1,
             "INSTALLED_W09_DUPLICATE_EVALUATION")
        evidence["phase"] = "installed-w11-review"
        evidence["installed_w11_review"] = reply(
            python(inputs / "tools" / "check_personal_cloud_w11.py", installed, cwd=scratch),
            "INSTALLED_W11_REVIEW", "INSTALLED_W11_SYNTHETIC_REVIEW_PASS")
        evidence["phase"] = "installed-w10-local-asset"
        evidence["installed_w10_local_asset"] = reply(
            python(inputs / "tools" / "check_personal_cloud_w10.py", installed, cwd=scratch),
            "INSTALLED_W10_LOCAL_ASSET", "INSTALLED_W10_LOCAL_ASSET_REUSE_PASS")
        evidence["phase"] = "installed-w10-task-reuse"
        trial = python(inputs / "tools" / "check_personal_cloud_task_reuse.py",
                       installed, scratch, commit, pin, cwd=scratch)
        if trial.returncode != 0:
            line = json.loads(trial.stdout).get("witness_line")
            if type(line) is int:
                evidence["installed_task_reuse_failure_line"] = line
        task = reply(trial, "INSTALLED_TASK_REUSE", "INSTALLED_W10_TASK_REUSE_PASS")
        need(not trial.stderr and task["candidate_commit"] == commit and task["bundle_sha256"] == pin
             and task["formal_acceptance"] is False and task["linux_nonroot"] is None,
             "INSTALLED_TASK_REUSE_BINDING_FAILED")
        evidence["installed_task_reuse"] = task
        evidence["phase"] = "installed-w12-workspace-metadata"
        evidence["installed_w12_metadata"] = reply(
            python(inputs / "tools" / "check_personal_cloud_w12.py", installed, scratch, cwd=scratch),
            "INSTALLED_W12_METADATA", "INSTALLED_W12_METADATA_PROJECTION_PASS")
        evidence["phase"] = "installed-w14-doctor"
        evidence["installed_doctor"] = reply(
            python(inputs / "tools" / "check_personal_cloud_doctor.py", installed, scratch, cwd=scratch),
            "INSTALLED_W14_DOCTOR", "INSTALLED_W14_DOCTOR_PASS")
    evidence["phase"] = "installed-edit-intent-baseline"
    historical = inputs / "historical-preview.zip"
    previous_pin = "9b5b0ee8e1cc7cba914e5c8edcf87f84569b59019f9652fcde386cf4f9f1517d"
    need(sha256(historical.read_bytes()).hexdigest() == previous_pin, "HISTORICAL_EDIT_BUNDLE_PIN")
    previous_root = scratch / "historical-workspace"
    previous_root.mkdir()
    reply(python(install, "init-workspace", previous_root, cwd=scratch),
          "HISTORICAL_INSTALLER_INIT", "WORKSPACE_READY")
    previously_installed = reply(
        python(install, "install", historical, "--sha256", previous_pin,
               "--workspace", previous_root, cwd=scratch),
        "HISTORICAL_INSTALLER_INSTALL", "FILES_INSTALLED_NOT_EXECUTED")
    previous_label = "distillflow-personal-cloud@0.17.0"
    need(previously_installed["workspace_relative_path"] == previous_label
         and previously_installed["sha256"] == previous_pin, "HISTORICAL_EDIT_INSTALL_UNEXPECTED")
    previous = previous_root / previous_label
    evidence["phase"] = "installed-edit-intent-comparison"
    compare = python(inputs / "tools" / "check_personal_cloud_edit_intent.py",
                     installed, previous, scratch, commit, pin, cwd=scratch)
    if compare.returncode != 0:
        try:
            intent_reason = json.loads(compare.stdout)["reason"]
        except (TypeError, KeyError, ValueError):
            intent_reason = ""
        if isinstance(intent_reason, str) and re.fullmatch(r"INTENT_[A-Z_0-9]{3,76}", intent_reason):
            evidence["edit_intent_failure_category"] = intent_reason
    evidence["edit_intent_clarification"] = reply(
        compare, "INSTALLED_EDIT_INTENT", "INSTALLED_W06_EDIT_INTENT_CLARIFICATION_PASS")
    evidence["phase"] = "installed-edit-intent-binding-baseline"
    previous_archive = inputs / "historical-intent-binding.zip"
    binding_previous_pin = "17c51dfcb6bd76291864d230357ca716c9740480530730b39b668bac36f32999"
    need(sha256(previous_archive.read_bytes()).hexdigest() == binding_previous_pin,
         "HISTORICAL_BINDING_BUNDLE_PIN")
    binding_previous_root = scratch / "historical-binding-workspace"
    binding_previous_root.mkdir()
    reply(python(install, "init-workspace", binding_previous_root, cwd=scratch),
          "HISTORICAL_BINDING_INSTALLER_INIT", "WORKSPACE_READY")
    binding_previous_label = "distillflow-personal-cloud@0.18.0"
    binding_previous_receipt = reply(
        python(install, "install", previous_archive, "--sha256", binding_previous_pin,
               "--workspace", binding_previous_root, cwd=scratch),
        "HISTORICAL_BINDING_INSTALLER_INSTALL", "FILES_INSTALLED_NOT_EXECUTED")
    need(binding_previous_receipt["workspace_relative_path"] == binding_previous_label
         and binding_previous_receipt["sha256"] == binding_previous_pin, "HISTORICAL_BINDING_INSTALL_UNEXPECTED")
    evidence["phase"] = "installed-edit-intent-binding-comparison"
    # The ordinary-user lane waits through one real unanswered challenge.
    # Do not repeat it in the separate Firefox regression.
    intent_binding = run([sys.executable, "-I", "-B", "-S",
                          inputs / "tools" / "check_personal_cloud_intent_binding.py",
                          installed, binding_previous_root / binding_previous_label,
                          scratch, commit, pin, *([] if workspace_mode else ["--selected-preview"])],
                         scratch, timeout=90 if workspace_mode else 180)
    if intent_binding.returncode != 0:
        try:
            binding_reason = json.loads(intent_binding.stdout)["reason"]
        except (TypeError, KeyError, ValueError):
            binding_reason = ""
        if isinstance(binding_reason, str) and re.fullmatch(r"BOUND_INTENT_[A-Z_0-9]{3,68}", binding_reason):
            evidence["edit_intent_binding_failure_category"] = binding_reason
    evidence["edit_intent_binding"] = reply(
        intent_binding, "INSTALLED_EDIT_INTENT_BINDING", "INSTALLED_W06_EDIT_INTENT_BINDING_PASS")
    need(evidence["edit_intent_binding"]["followup"]["status"] == "INSTALLED_RETAINED_FOLLOWUP_034",
         "RETAINED_FOLLOWUP_NOT_VERIFIED")
    if workspace_mode:
        old062 = inputs / "historical-integer-workbench.zip"
        integer_cli = ["integer-workbench-062", str(old062), str(install)] if old062.is_file() else []
        evidence["phase"] = ("installed-w12-research-browser" if research_panel else
                             "installed-w12-half-browser" if half_panel else "installed-w12-browser")
        check = subprocess.run([sys.executable, "-I", "-B", "-S",
                                str(inputs / "tools" / "check_personal_cloud_workspace_preview.py"),
                                str(installed), str(scratch), commit, pin,
                                *(["first-task-keep-072"] if first_keep_072 else []),
                                *(["integer-pilot-074"] if integer_pilot_074 else []),
                                *(["pinned-result-064"] if retain_pinned_064 else []),
                                *(["first-task"] if first_panel else ["resume-recovery"] if resume_panel else ["review-result"] if review_panel else ["pinned-data"] if data_panel else ["shadow"] if shadow_panel else ["research"] if research_panel else ["half"] if half_panel else []), *integer_cli,
                                *(["preview-task-075"] if selected_task_075 else [])],
                               cwd=scratch, stdin=subprocess.DEVNULL, capture_output=True,
                               timeout=870 if integer_cli else 710 if first_panel else 610 if resume_panel else 440 if data_panel else 225, check=False)
        report = json.loads(check.stdout)
        if check.returncode != 0:
            reason = report.get("reason")
            if isinstance(reason, str) and re.fullmatch(r"WORKSPACE_[A-Z0-9_]{2,70}", reason):
                evidence["workspace_failure"] = reason
                evidence["workspace"] = report
            raise RuntimeError("WORKSPACE_BROWSER_HOLD")
        need(not check.stderr and report["status"] == "INSTALLED_W12_BROWSER_PREVIEW_PASS"
             and report["candidate_commit"] == commit and report["bundle_sha256"] == pin
             and (not research_panel or report["research"]["status"] == "INSTALLED_W12_RESEARCH_BROWSER_PASS")
             and (not integer_cli or report["integer_workbench_062"]["status"] == "INSTALLED_INTEGER_PROPOSAL_WORKBENCH_PASS_062")
             and (not first_panel or report["first_047"]["status"] == "INSTALLED_FIRST_TASK_PASS_047")
             and (not retain_pinned_064 or report["pinned_keep_064"]["status"] == "INSTALLED_PINNED_RESULT_KEEP_PASS_064")
             and (not resume_panel or report["resume_046"]["status"] == "INSTALLED_WORKSPACE_RESUME_PASS_046")
             and (not review_panel or report["result_view"]["status"] == "INSTALLED_RESULT_VIEW_PASS")
             and (not data_panel or report["pinned_data"]["status"] == "INSTALLED_PINNED_DATA_PASS")
             and (not shadow_panel or report["shadow"]["status"] == "INSTALLED_W13_SHADOW_PASS")
             and (not half_panel or report["half"]["status"] == "INSTALLED_W12_HALF_BROWSER_PASS")
             and (not half_panel or report["handoff"]["status"] == "INSTALLED_WINDOWS_TASK_RESULT_PASS")
             and archive.read_bytes() == original, "WORKSPACE_BROWSER_PROOF")
        evidence["workspace"] = report
        evidence["phase"] = "complete"
        evidence["status"] = "WINDOWS_STANDARD_USER_WORKSPACE_PASS"
        return
    need(evidence["edit_intent_binding"]["selected"]["status"] == "INSTALLED_SELECTED_PREVIEW_037",
         "SELECTED_PREVIEW_NOT_VERIFIED")
    evidence["phase"] = "installed-proposal-scope-review"
    evidence["proposal_scope_review"] = reply(
        python(inputs / "tools" / "check_personal_cloud_proposal_scope_review.py",
               installed / "preview" / "launch.py", scratch / "proposal-review-038", cwd=scratch),
        "INSTALLED_PROPOSAL_SCOPE_REVIEW", "INSTALLED_PROPOSAL_SCOPE_REVIEW_038")
    evidence["phase"] = "installed-proposal-review-copy"
    proposal_copy = python(inputs / "tools" / "check_personal_cloud_proposal_review_copy.py",
                           installed / "preview" / "launch.py", scratch / "proposal-copy-039",
                           "--verify-receiver", cwd=scratch)
    if proposal_copy.returncode != 0:
        category = re.search(r"(?m)^RuntimeError: (COPY_0(?:39|45)_[A-Z_0-9]{2,70})$", proposal_copy.stderr)
        evidence["proposal_review_copy_failure_category"] = category[1] if category else "RECEIVER_UNCLASSIFIED"
    evidence["proposal_review_copy"] = reply(
        proposal_copy, "INSTALLED_PROPOSAL_REVIEW_COPY", "INSTALLED_PROPOSAL_REVIEW_COPY_039")
    need(evidence["proposal_review_copy"]["receiver_045"]["status"] ==
         "INSTALLED_PROPOSAL_REVIEW_COPY_VERIFY_PASS_045", "INSTALLED_PROPOSAL_COPY_RECEIVER_NOT_VERIFIED")
    task_text = inputs / "tools" / "check_personal_cloud_selected_task_text_056.py"
    if task_text.is_file():
        evidence["phase"] = "installed-selected-task-text-056"
        result_056 = python(task_text, installed, scratch, inputs / "historical-task-text.zip",
                            install, cwd=scratch)
        if result_056.returncode != 0:
            safe = re.search(r"\bTEXT_056_[A-Z_0-9]{3,70}\b", result_056.stderr)
            evidence["task_text_056_failure"] = safe[0] if safe else "TEXT_056_UNCLASSIFIED"
        evidence["task_text_056"] = reply(result_056, "TASK_TEXT_056", "INSTALLED_SELECTED_TASK_TEXT_PASS_056")
    suspension_tool = inputs / "tools" / "check_personal_cloud_suspension_recovery_048.py"
    if suspension_tool.is_file():
        evidence["phase"] = "installed-restricted-suspension-recovery-048"
        restage_050 = (inputs / "restage-050.mode").is_file()
        continue_055 = (inputs / "continue-055.mode").is_file()
        need(not continue_055 or restage_050, "CONTINUATION_055_PRODUCER_REQUIRED")
        proof = run([sys.executable, "-I", "-B", "-S", suspension_tool, installed,
                     scratch / "suspension-048", *(["--restage-050"] if restage_050 else []),
                     *(["--continue-055"] if continue_055 else [])],
                    scratch, timeout=210 if continue_055 else 165 if restage_050 else 90)
        if proof.returncode != 0:
            safe = re.search(r"(?m)^RuntimeError: ((?:RECOVERY_048|RESTAGE_050)_[A-Z_0-9]{3,75})$", proof.stderr)
            evidence["suspension_recovery_048_failure"] = safe[1] if safe else "RECOVERY_048_UNCLASSIFIED"
        evidence["suspension_recovery_048"] = reply(
            proof, "INSTALLED_RESTRICTED_SUSPENSION_RECOVERY_048",
            "INSTALLED_RESTRICTED_SUSPENSION_RECOVERY_PASS_048")
        if restage_050:
            evidence["restage_050"] = evidence["suspension_recovery_048"].get("restage_050", {})
            need(evidence["restage_050"].get("status") == "INSTALLED_PAUSED_WORK_RESTAGE_PASS_050",
                 "INSTALLED_PAUSED_WORK_RESTAGE_050_NOT_VERIFIED")
        if continue_055:
            evidence["continuation_055"] = evidence["restage_050"].get("continuation_055", {})
            need(evidence["continuation_055"].get("status") == "INSTALLED_PAUSED_CONTEXT_CONTINUATION_PASS_055",
                 "INSTALLED_PAUSED_CONTEXT_CONTINUATION_055_NOT_VERIFIED")
    ref_tool = inputs / "tools" / "check_personal_cloud_machine_reference_051.py"
    if ref_tool.is_file():
        evidence["phase"] = "installed-machine-reference-051"
        proof = python(ref_tool, installed, scratch / "reference-051", cwd=scratch)
        if proof.returncode != 0:
            code = re.search(r"(?m)^RuntimeError: (REFERENCE_051_[A-Z_0-9]{3,75})$", proof.stderr)
            evidence["reference_051_failure"] = code[1] if code else "REFERENCE_051_UNCLASSIFIED"
        evidence["reference_051"] = reply(proof, "INSTALLED_MACHINE_REFERENCE_051",
                                          "INSTALLED_MACHINE_REFERENCE_PREPARE_PASS_051")
    pair_tool = inputs / "tools" / "check_personal_cloud_two_turn_reference_054.py"
    if pair_tool.is_file():
        evidence["phase"] = "installed-two-turn-reference-054"
        proof = run([sys.executable, "-I", "-B", "-S", pair_tool, installed,
                     scratch / "reference-054"], scratch, timeout=120)
        if proof.returncode != 0:
            code = re.search(r"(?m)^RuntimeError: (REFERENCE_054_[A-Z_0-9]{3,75})$", proof.stderr)
            evidence["reference_054_failure"] = code[1] if code else "REFERENCE_054_UNCLASSIFIED"
        evidence["reference_054"] = reply(proof, "INSTALLED_TWO_TURN_REFERENCE_054",
                                          "INSTALLED_TWO_TURN_REFERENCE_PASS_054")
    evidence["phase"] = "installed-interactive-handoff-review"
    handoff_review = python(inputs / "tools" / "check_personal_cloud_handoff_review.py",
                            installed, scratch, commit, pin, cwd=scratch)
    if handoff_review.returncode != 0:
        try:
            handoff_reason = json.loads(handoff_review.stdout)["reason"]
        except (TypeError, KeyError, ValueError):
            handoff_reason = ""
        if isinstance(handoff_reason, str) and re.fullmatch(r"REVIEW_[A-Z_0-9]{4,70}", handoff_reason):
            evidence["handoff_review_failure_category"] = handoff_reason
    evidence["interactive_handoff_review"] = reply(
        handoff_review, "INSTALLED_HANDOFF_REVIEW", "INSTALLED_W12_INTERACTIVE_HANDOFF_REVIEW_PASS")
    observed = evidence["interactive_handoff_review"]
    need(not handoff_review.stderr and observed["candidate_commit"] == commit and observed["bundle_sha256"] == pin
         and observed["fallback"]["status"] == "INSTALLED_W09_BOUNDED_FALLBACK_PASS"
         and observed["fallback"]["result_readback"] == "INSTALLED_W09_RETAINED_OUTCOME_033"
         and observed["fallback"]["installed_module_counters_and_faults"]["lost_ack"]["status"]
             == "RETAINED_RESULT_VERIFIED"
         and observed["fallback"]["release"] is False, "INSTALLED_FALLBACK_REVIEW")
    witness_077 = inputs / "tools" / "check_personal_cloud_handoff_result_readback_077.py"
    if witness_077.is_file():
        evidence["phase"] = "installed-w09-handoff-result-readback-077"
        tested_077 = python(witness_077, installed, scratch, commit, pin, cwd=scratch)
        if tested_077.returncode != 0:
            try:
                tag_077 = json.loads(tested_077.stdout).get("reason", "")
            except (ValueError, AttributeError, TypeError):
                tag_077 = ""
            evidence["handoff_result_077_failure"] = (
                tag_077 if isinstance(tag_077, str) and re.fullmatch(r"REVIEW_[A-Z_0-9]{4,70}", tag_077)
                else "UNCLASSIFIED_077")
        result_077 = reply(tested_077, "INSTALLED_W09_HANDOFF_RESULT_READBACK_077", "INSTALLED_W09_CONFIRMED_HANDOFF_RESULT_READBACK_PASS_077")
        need(not tested_077.stderr and result_077["candidate_commit"] == commit
             and result_077["bundle_sha256"] == pin,
             "INSTALLED_W09_HANDOFF_RESULT_READBACK_077_BINDING")
        evidence["handoff_result_readback_077"] = result_077
    witness_078 = inputs / "tools" / "task-bound-078" / "check_personal_cloud_task_bound_integer_verdict_078.py"
    if witness_078.is_file():
        evidence["phase"] = "installed-task-bound-integer-verdict-078"
        tested_078 = python(witness_078, installed, scratch, cwd=scratch)
        result_078 = reply(tested_078, "INSTALLED_TASK_BOUND_INTEGER_VERDICT_078", "INSTALLED_TASK_BOUND_INTEGER_VERDICT_PASS_078")
        need(not tested_078.stderr and result_078["real_cases"] == 2
             and result_078["match_exit"] == 0 and result_078["mismatch_exit"] == 3
             and result_078["zero_verifier_boundary"], "INSTALLED_TASK_BOUND_INTEGER_VERDICT_078_OUTPUT")
        evidence["task_bound_integer_verdict_078"] = result_078
    witness_079 = inputs / "tools" / "check_personal_cloud_selected_reference_draft_handoff_079.py"
    if witness_079.is_file():
        evidence["phase"] = "installed-selected-reference-draft-handoff-079"
        tested_079 = python(witness_079, installed, scratch, cwd=scratch)
        result_079 = reply(tested_079, "INSTALLED_SELECTED_REFERENCE_DRAFT_HANDOFF_079", "INSTALLED_SELECTED_REFERENCE_DRAFT_HANDOFF_PASS_079")
        need(not tested_079.stderr and result_079["native_byte_and_exit_parity"] is True
             and result_079["native_stdout_eol"] == "0d0a" and result_079["originals_removed"] is True
             and result_079["inert_role"] is True and result_079["refusal_count"] == 15
             and result_079["producer_zero_reference_access"] is True
             and result_079["receiver_no_reference_decode_or_emit"] is True,
             "INSTALLED_SELECTED_REFERENCE_DRAFT_HANDOFF_079_OUTPUT")
        evidence["selected_reference_draft_handoff_079"] = result_079
    witness_080 = inputs / "tools" / "check_personal_cloud_review_selected_reference_draft_080.py"
    if witness_080.is_file():
        evidence["phase"] = "installed-review-selected-reference-draft-080"
        tested_080 = python(witness_080, installed, scratch, cwd=scratch)
        result_080 = reply(tested_080, "INSTALLED_REVIEW_SELECTED_REFERENCE_DRAFT_080", "INSTALLED_REVIEW_SELECTED_REFERENCE_DRAFT_PASS_080")
        need(not tested_080.stderr and result_080["native_byte_and_exit_parity"] is True
             and result_080["native_stdout_eol"] == "0d0a" and result_080["originals_removed"] is True
             and result_080["review_reference_decodes"] == 0 and result_080["adoption_reference_decodes"] == 1, "INSTALLED_REVIEW_SELECTED_REFERENCE_DRAFT_080_STDERR")
        evidence["installed_review_selected_reference_draft_080"] = result_080
    evidence["phase"] = "installed-w09-precise-history"
    evidence["installed_w09_precise_history"] = reply(
        python(inputs / "tools" / "check_personal_cloud_w09_precise_history.py",
               installed, scratch, commit, pin,
               inputs / "tools" / "w09_baseline_fixture_handoff.py",
               inputs / "tools" / "w09_baseline_state_017.py", cwd=scratch),
        "INSTALLED_W09_PRECISE_HISTORY", "INSTALLED_W09_PRECISE_HISTORY_PASS")
    evidence["phase"] = "complete"
    evidence["status"] = "WINDOWS_STANDARD_USER_INSTALL_PASS"


if __name__ == "__main__":
    evidence = {"phase": "start", "status": "HOLD", "sha256": sys.argv[2] if len(sys.argv) > 2 else "",
                "owner_machine_acceptance": "not_run", "formal_w07_acceptance": False}
    try:
        expected_sid, bundle_pin, input_root, scratch_root, expected_commit, *kit_args = sys.argv[1:]
        need(len(kit_args) in (0, 4, 5) or kit_args in (["intent-binding-baseline-022"], ["workspace-preview-024"], ["workspace-half-029"], ["workspace-research-032"], ["workspace-shadow-040"], ["workspace-pinned-data-043"], ["workspace-result-view-044"], ["workspace-resume-recovery-046"], ["workspace-first-task-047"], ["workspace-pinned-result-064"], ["workspace-integer-pilot-074"], ["workspace-first-task-keep-072"], ["workspace-selected-task-075"], ["workspace-bound-integer-081"]),
             "UNEXPECTED_KIT_FIXTURE_ARGUMENTS")
        main(evidence, expected_sid, bundle_pin, Path(input_root), Path(scratch_root), expected_commit, kit_args)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired) as exc:
        code = str(exc)
        evidence["reason"] = code if re.fullmatch(r"[A-Z_]{4,64}", code) else type(exc).__name__
    print(json.dumps(evidence, sort_keys=True))
    raise SystemExit(0 if evidence["status"] in ("WINDOWS_STANDARD_USER_WORKSPACE_PASS", "WINDOWS_STANDARD_USER_INSTALL_PASS",
                                                 "WINDOWS_STANDARD_USER_INSTALL_KIT_PASS",
                                                 "WINDOWS_STANDARD_USER_BASELINE_PASS") else 2)
