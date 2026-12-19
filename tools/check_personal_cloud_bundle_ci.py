"""Exercise the cloud preview bundle; Windows verified staging is not installation."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

import bundle_installer as installer


REPO = Path(__file__).resolve().parents[1]
TOOLS = REPO / "tools"
LABEL = "distillflow-personal-cloud@0.79.0"
RUNNER_ENV = {
    name: val
    for name, val in os.environ.items()
    if name.upper() not in {"PYTHONHOME", "PYTHONPATH", "DEEPSEEK_API_KEY"}
}


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def run_python(script, args, *, cwd, isolated=False, capture=False, timeout=120):
    flags = ["-I", "-B", "-S"] if isolated else ["-B", "-S"]
    return subprocess.run(
        [sys.executable, *flags, str(script), *map(str, args)],
        cwd=cwd,
        env=RUNNER_ENV,
        check=True,
        capture_output=capture,
        text=True,
        encoding="utf-8",
        timeout=timeout,
    )


def build(output):
    output.parent.mkdir()
    result = run_python(
        TOOLS / "build_personal_cloud_bundle.py",
        ("--output", output),
        cwd=REPO,
    )
    need(result.returncode == 0 and output.is_file(), "build did not produce the requested archive")
    return output.read_bytes()


def checked_bodies(raw, pin):
    manifest, bodies = installer.verify(raw, pin)
    need(manifest["id"] + "@" + manifest["version"] == LABEL, "unexpected package label")
    required = {
        "distillflow/personal_rt_coverage_cli.py", "distillflow/personal_rt_coverage.py",
        "distillflow/fixture_shared_memory.py", "distillflow/fixture_shared_memory_restart.py",
        "distillflow/fixture_fallback.py", "distillflow/retained_followup.py", "distillflow/selected_preview.py", "distillflow/proposal_scope_review.py", "distillflow/proposal_review_copy.py", "distillflow/handoff_review_cli.py",
        "distillflow/fixture_handoff.py", "distillflow/fixture_evidence_review.py", "distillflow/research.py", "distillflow/task_reuse.py", "distillflow/workspace.py",
        "distillflow/workspace_preview.py", "distillflow/workspace_half.py", "distillflow/workspace_shadow.py", "distillflow/task_result_handoff.py", "distillflow/workspace_research.py",
        "preview/launch.py", "distillflow/personal_prepare_cli.py",
        "distillflow/r57_q01_protected.py", "distillflow/q04_live_review.py",
        "distillflow/paired_ledger.py", "distillflow/fixture_published_context.py",
        "distillflow/fixture_restart_context.py", "distillflow/personal_fixture_cli.py",
        "distillflow/patch_transaction.py", "distillflow/patch_test_policy.py",
        "distillflow/selected_task_intent.py",
    }
    need(required <= bodies.keys(), "candidate runtime modules are missing from bundle")
    source = json.loads(bodies["SOURCE-PROVENANCE.json"])
    need(source["candidate_commit"] == os.environ["GITHUB_SHA"], "archived source is not the candidate under test")
    return bodies


def require_rejection(function, expected_reason):
    try:
        function()
    except installer.Held as exc:
        need(str(exc) == expected_reason, "wrong refusal: " + str(exc))
    else:
        raise RuntimeError("expected rejection: " + expected_reason)


def linux_proof(root):
    first = build(root / "clean-a" / "preview.zip")
    second = build(root / "clean-b" / "preview.zip")
    pin = sha256(first).hexdigest()
    need(first == second and sha256(second).hexdigest() == pin, "clean builds differ")
    bodies = checked_bodies(first, pin)
    workspace = root / "private-workspace"
    workspace.mkdir(mode=0o700)
    mode = workspace.stat()
    need(mode.st_uid == os.geteuid() and stat.S_IMODE(mode.st_mode) == 0o700,
         "workspace is not private to the runner")
    need(os.geteuid() != 0, "Linux installation must run as a non-root user")
    installer.consent_workspace(workspace, initialize=True)
    initialized = {p.name for p in workspace.iterdir()}
    tampered = bytes([first[0] ^ 1]) + first[1:]
    require_rejection(lambda: installer.install(workspace, tampered, pin),
                      "archive digest or size mismatch")
    need(initialized == {p.name for p in workspace.iterdir()},
         "rejected tampered archive changed workspace entries")
    receipt = installer.install(workspace, first, pin)
    need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
         and receipt["workspace_relative_path"] == LABEL and receipt["sha256"] == pin,
         "installer returned an unexpected receipt")
    installed = workspace / LABEL
    receipt_file = installed / installer.MANIFEST
    saved_receipt = receipt_file.read_bytes()
    need(json.loads(saved_receipt) == receipt, "published receipt differs")
    for name, body in bodies.items():
        need(installed.joinpath(*name.split("/")).read_bytes() == body,
             "installed payload differs from verified archive")
    sentinel = installed / ".ci-do-not-overwrite"
    sentinel.write_bytes(b"original installation")
    require_rejection(lambda: installer.install(workspace, first, pin),
                      "destination already exists; not overwritten")
    need(sentinel.read_bytes() == b"original installation"
         and receipt_file.read_bytes() == saved_receipt,
         "rejected reinstall changed the sentinel or receipt")
    cwd = root / "outside-checkout"
    cwd.mkdir()
    help_result = run_python(installed / "preview" / "launch.py", ("--help",),
                             cwd=cwd, isolated=True, capture=True)
    need("usage:" in help_result.stdout.lower(), "installed launcher did not show usage")
    print(help_result.stdout, end="")
    if os.getenv("DISTILLFLOW_FIXTURE_OCCURRENCE_065") == "1":
        try:
            proof_065 = run_python(TOOLS / "check_personal_cloud_fixture_occurrence_065.py",
                                   (installed, root), cwd=cwd, isolated=True, capture=True, timeout=100)
        except subprocess.CalledProcessError as exc:
            code = re.search(r"(?m)^RuntimeError: (OCCURRENCE_065_[A-Z_0-9]{3,75})$", exc.stderr or "")
            raise RuntimeError(code[1] if code else "OCCURRENCE_065_UNCLASSIFIED") from None
        need(not proof_065.stderr and json.loads(proof_065.stdout)["status"] ==
             "INSTALLED_FIXTURE_OCCURRENCE_PASS_065", "installed Linux 065 occurrence witness failed")
        print(proof_065.stdout, end="")
    if os.getenv("DISTILLFLOW_PINNED_RESULT_064") == "1":
        try:
            proof_064 = run_python(TOOLS / "check_personal_cloud_pinned_data.py",
                                   ("--linux-retention-064", installed, root),
                                   cwd=cwd, isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            category = re.search(r"(?m)^RuntimeError: (KEEP_0(?:64|69)_[A-Z_0-9]{3,75})$", exc.stderr or "")
            raise RuntimeError(category[1] if category else "KEEP_064_UNCLASSIFIED") from None
        need(not proof_064.stderr and json.loads(proof_064.stdout)["status"] ==
             "INSTALLED_LINUX_PINNED_RESULT_READ_PASS_064", "installed Linux 064 pinned result witness failed")
        print(proof_064.stdout, end="")
    if os.getenv("DISTILLFLOW_INTEGER_WORKBENCH_062") == "1":
        try:
            proof_062 = run_python(TOOLS / "check_personal_cloud_integer_workbench_062.py",
                                   (installed / "preview" / "launch.py", root / "integer-workbench-062"),
                                   cwd=cwd, isolated=True, capture=True, timeout=90)
        except subprocess.CalledProcessError as exc:
            category = re.search(r"(?m)^RuntimeError: (WORKBENCH_062_[A-Z_0-9]{3,75})$", exc.stderr or "")
            raise RuntimeError(category[1] if category else "WORKBENCH_062_UNCLASSIFIED") from None
        need(not proof_062.stderr and json.loads(proof_062.stdout)["status"] ==
             "INSTALLED_LINUX_INTEGER_WORKBENCH_REFUSED_062", "installed Linux 062 workbench boundary failed")
        print(proof_062.stdout, end="")
    if os.getenv("DISTILLFLOW_REVIEWED_DRAFT_063") == "1":
        goal_archive = os.getenv("DISTILLFLOW_GOAL_REVIEW_BASELINE")
        goal_args = (goal_archive,) if goal_archive else ()
        try:
            proof_063 = run_python(TOOLS / "check_personal_cloud_use_reviewed_draft_063.py",
                                   (installed, root, os.environ["DISTILLFLOW_REVIEWED_DRAFT_BASELINE"],
                                    TOOLS / "bundle_installer.py", *goal_args), cwd=cwd,
                                   isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            category = re.search(r"(?m)^RuntimeError: (REVIEWED_063_[A-Z_0-9]{3,75})$", exc.stderr or "")
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", exc.stderr or "")
            raise RuntimeError(category[1] if category else
                               "REVIEWED_063_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN")) from None
        need(not proof_063.stderr and json.loads(proof_063.stdout)["status"] ==
             "INSTALLED_USE_REVIEWED_DRAFT_PASS_063", "installed Linux 063 reviewed draft failed")
        if goal_args:
            need(json.loads(proof_063.stdout)["goal_change_070"]["native_unsent_bytes_equal"] is True,
                 "installed Linux 070 goal change proof missing")
        print(proof_063.stdout, end="")
    if os.getenv("DISTILLFLOW_INTEGER_PROPOSAL_061") == "1":
        try:
            proof_061 = run_python(TOOLS / "check_personal_cloud_integer_proposal_review_061.py",
                                   (installed, root, os.environ["DISTILLFLOW_INTEGER_PROPOSAL_BASELINE"],
                                    TOOLS / "bundle_installer.py"), cwd=cwd,
                                   isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            category = re.search(r"(?m)^RuntimeError: (PROPOSAL_061_[A-Z_0-9]{3,75})$", exc.stderr or "")
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", exc.stderr or "")
            raise RuntimeError(category[1] if category else
                               "PROPOSAL_061_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN")) from None
        need(not proof_061.stderr and json.loads(proof_061.stdout)["status"] ==
             "INSTALLED_INTEGER_PROPOSAL_REVIEW_PASS_061", "installed Linux 061 integer proposal review failed")
        print(proof_061.stdout, end="")
    if os.getenv("GITHUB_REF") == "refs/heads/work/w06-w11-installed-task-bound-integer-verdict-078":
        tested_078 = run_python(TOOLS / "check_personal_cloud_task_bound_integer_verdict_078.py",
                                (installed, root), cwd=cwd, isolated=True, capture=True, timeout=120)
        result_078 = json.loads(tested_078.stdout)
        need(not tested_078.stderr and result_078["status"] == "INSTALLED_TASK_BOUND_INTEGER_VERDICT_PASS_078"
             and result_078["real_cases"] == 2 and result_078["match_exit"] == 0
             and result_078["mismatch_exit"] == 3 and result_078["zero_verifier_boundary"],
             "installed Linux task-bound integer verdict failed")
        print(tested_078.stdout, end="")
    if os.getenv("GITHUB_REF") in ("refs/heads/work/w06-w09-installed-selected-reference-draft-handoff-079", "refs/heads/work/w06-w09-installed-review-selected-reference-draft-080"):
        tested_079 = run_python(TOOLS / "check_personal_cloud_selected_reference_draft_handoff_079.py",
                                (installed, root), cwd=cwd, isolated=True, capture=True, timeout=120)
        result_079 = json.loads(tested_079.stdout)
        need(not tested_079.stderr and result_079["status"] == "INSTALLED_SELECTED_REFERENCE_DRAFT_HANDOFF_PASS_079"
             and result_079["native_byte_and_exit_parity"] is True
             and result_079["native_stdout_eol"] == "0a" and result_079["originals_removed"] is True
             and result_079["inert_role"] is True and result_079["refusal_count"] == 15
             and result_079["producer_zero_reference_access"] is True
             and result_079["receiver_no_reference_decode_or_emit"] is True,
             "installed Linux selected reference draft handoff failed")
        print(tested_079.stdout, end="")
    if os.getenv("GITHUB_REF") == "refs/heads/work/w06-w09-installed-review-selected-reference-draft-080":
        try:
            tested_080 = run_python(TOOLS / "check_personal_cloud_review_selected_reference_draft_080.py", (installed, root),
                                    cwd=cwd, isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            # Fixed public synthetic witness only. Preserve its exact failing assertion in CI.
            raise RuntimeError(f"080 installed witness failed: {exc.stderr[-4000:]}") from exc
        result_080 = json.loads(tested_080.stdout)
        need(not tested_080.stderr and result_080["status"] == "INSTALLED_REVIEW_SELECTED_REFERENCE_DRAFT_PASS_080" and result_080["native_byte_and_exit_parity"] is True
             and result_080["native_stdout_eol"] == "0a" and result_080["originals_removed"] is True
             and result_080["review_reference_decodes"] == 0 and result_080["adoption_reference_decodes"] == 1,
             "installed Linux retained reference draft revision failed")
        print(tested_080.stdout, end="")
    if os.getenv("GITHUB_REF") == "refs/heads/work/w06-w11-w12-installed-task-bound-integer-verdict-view-081":
        try:
            tested_081 = run_python(TOOLS / "check_personal_cloud_task_bound_integer_view_081.py", ("--linux", installed, root),
                                    cwd=cwd, isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"081 installed synthetic witness failed: {exc.stderr[-4000:]}") from exc
        result_081 = json.loads(tested_081.stdout)
        need(not tested_081.stderr and result_081["status"] == "INSTALLED_TASK_BOUND_INTEGER_VIEW_PASS_081"
             and result_081["platform"] == "linux" and result_081["formal_acceptance"] is False,
             "installed Linux 081 refusal or legacy bound CLI regression failed")
        print(tested_081.stdout, end="")
    if os.getenv("GITHUB_REF") == "refs/heads/work/w06-w11-w13-installed-task-bound-verdict-readback-082":
        try:
            tested_082 = run_python(TOOLS / "check_personal_cloud_task_bound_verdict_readback_082.py", (installed, root),
                                    cwd=cwd, isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"082 installed synthetic witness failed: {exc.stderr[-4000:]}") from exc
        result_082 = json.loads(tested_082.stdout)
        need(not tested_082.stderr and result_082["status"] == "INSTALLED_TASK_BOUND_VERDICT_READBACK_PASS_082"
             and result_082["platform"] == "linux" and result_082["formal_acceptance"] is False,
             "installed Linux 082 pinned verdict readback failed")
        print(tested_082.stdout, end="")
    if os.getenv("GITHUB_REF") == "refs/heads/work/w08-w09-synthetic-bound-receive-083":
        try:
            tested_083 = run_python(TOOLS / "check_personal_cloud_w08_w09_bound_receive_083.py", (installed, root),
                                    cwd=cwd, isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"083 installed synthetic witness failed: {exc.stderr[-4000:]}") from exc
        result_083 = json.loads(tested_083.stdout)
        need(not tested_083.stderr and result_083["status"] == "INSTALLED_W08_W09_BOUND_RECEIVE_PASS_083"
             and result_083["platform"] == "linux" and result_083["formal_acceptance"] is False,
             "installed Linux 083 bound W08/W09 receive failed")
        print(tested_083.stdout, end="")
    if os.getenv("GITHUB_REF") == "refs/heads/work/w06-installed-explicit-task-pipe-084":
        try:
            tested_084 = run_python(TOOLS / "check_personal_cloud_task_pipe_084.py", (installed, root),
                                    cwd=cwd, isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"084 installed synthetic witness failed: {exc.stderr[-4000:]}") from exc
        result_084 = json.loads(tested_084.stdout)
        need(not tested_084.stderr and result_084["status"] == "INSTALLED_EXPLICIT_TASK_PIPE_PASS_084"
             and result_084["platform"] == "linux" and result_084["formal_acceptance"] is False,
             "installed Linux 084 explicit task pipe failed")
        print(tested_084.stdout, end="")
    focused_091 = os.getenv("GITHUB_REF") == "refs/heads/work/w09-installed-task-only-draft-resume-091"
    focused_087 = focused_091 or os.getenv("GITHUB_REF") == "refs/heads/work/w06-installed-pipe-use-reviewed-draft-087"
    if focused_087:
        archive_085 = Path(os.environ["RUNNER_TEMP"]) / "df-historical-pipe-review-085.zip"
        pin_085 = "6074bdcc3beabb824a7274d55d771d0d50720645c8328303cac654d80f16d7d8"
        old_raw = archive_085.read_bytes()
        need(len(old_raw) == 1081558, "085 package size differs")
        old_workspace = root / "private-workspace-085"
        old_workspace.mkdir(mode=0o700)
        installer.consent_workspace(old_workspace, initialize=True)
        old_receipt = installer.install(old_workspace, old_raw, pin_085)
        old_label = "distillflow-personal-cloud@0.75.0"
        need(old_receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
             and old_receipt["workspace_relative_path"] == old_label and old_receipt["sha256"] == pin_085,
             "085 installation receipt differs")
        installed_085 = old_workspace / old_label
    if focused_087 or os.getenv("GITHUB_REF") == "refs/heads/work/w06-installed-pipe-draft-revision-review-085":
        try:
            tested_085 = run_python(TOOLS / "check_personal_cloud_pipe_revision_review_085.py",
                                    (installed_085 if focused_087 else installed, root),
                                    cwd=cwd, isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"085 installed synthetic witness failed: {exc.stderr[-4000:]}") from exc
        result_085 = json.loads(tested_085.stdout)
        need(not tested_085.stderr and result_085["status"] == "INSTALLED_PIPE_DRAFT_REVISION_REVIEW_PASS_085"
             and result_085["platform"] == "linux" and result_085["formal_acceptance"] is False,
             "installed Linux 085 pipe draft revision review failed")
        print(tested_085.stdout, end="")
    if focused_087:
        try:
            tested_087 = run_python(TOOLS / "check_personal_cloud_pipe_use_reviewed_draft_087.py",
                                    (installed, installed_085, root), cwd=cwd,
                                    isolated=True, capture=True, timeout=150)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"087 installed synthetic witness failed: {exc.stderr[-4000:]}") from exc
        result_087 = json.loads(tested_087.stdout)
        need(not tested_087.stderr and result_087["status"] == "INSTALLED_PIPE_USE_REVIEWED_DRAFT_PASS_087"
             and result_087["platform"] == "linux" and result_087["formal_acceptance"] is False
             and archive_085.read_bytes() == old_raw, "installed Linux 087 review adoption failed")
        print(tested_087.stdout, end="")
    if focused_091:
        archive_087 = Path(os.environ["RUNNER_TEMP"]) / "df-historical-pipe-review-087.zip"
        pin_087 = "af1654425f812eda67b865311f38d35447fec4596537a805d9bd91a4c56993c8"
        raw_087 = archive_087.read_bytes()
        need(len(raw_087) == 1082483, "087 package size differs")
        old_workspace = root / "private-workspace-087"
        old_workspace.mkdir(mode=0o700)
        installer.consent_workspace(old_workspace, initialize=True)
        old_receipt = installer.install(old_workspace, raw_087, pin_087)
        old_label = "distillflow-personal-cloud@0.76.0"
        need(old_receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
             and old_receipt["workspace_relative_path"] == old_label and old_receipt["sha256"] == pin_087,
             "087 installation receipt differs")
        try:
            tested_091 = run_python(TOOLS / "check_personal_cloud_task_only_draft_resume_091.py",
                                    (installed, old_workspace / old_label, root), cwd=cwd,
                                    isolated=True, capture=True, timeout=170)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"091 installed synthetic witness failed: {exc.stderr[-4000:]}") from exc
        result_091 = json.loads(tested_091.stdout)
        need(not tested_091.stderr and result_091["status"] == "INSTALLED_TASK_ONLY_DRAFT_RESUME_091_PASS"
             and result_091["platform"] == "linux" and result_091["formal_acceptance"] is False
             and archive_087.read_bytes() == raw_087, "installed Linux 091 draft resume failed")
        print(tested_091.stdout, end="")
    if os.getenv("GITHUB_REF") == "refs/heads/work/w11-w13-installed-bound-mismatch-continuation-092":
        archive_091 = Path(os.environ["RUNNER_TEMP"]) / "df-historical-bound-mismatch-091.zip"
        pin_091 = "11e85126970f0d2844f42d9b68e815f31be788365146e242420a55ed04bd977e"
        raw_091 = archive_091.read_bytes()
        need(len(raw_091) == 1083885 and sha256(raw_091).hexdigest() == pin_091,
             "092 historical contrast archive differs")
        old_workspace = root / "private-workspace-091"
        old_workspace.mkdir(mode=0o700)
        installer.consent_workspace(old_workspace, initialize=True)
        old_receipt = installer.install(old_workspace, raw_091, pin_091)
        old_label = "distillflow-personal-cloud@0.77.0"
        need(old_receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
             and old_receipt["workspace_relative_path"] == old_label and old_receipt["sha256"] == pin_091,
             "092 historical contrast installation receipt differs")
        try:
            tested_092 = run_python(TOOLS / "check_personal_cloud_bound_mismatch_continuation_092.py",
                                    (installed, old_workspace / old_label, root), cwd=cwd,
                                    isolated=True, capture=True, timeout=230)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"092 installed synthetic witness failed: {exc.stderr[-4000:]}") from exc
        result_092 = json.loads(tested_092.stdout)
        continuation_sha = result_092.get("continuation_sha256", "")
        need(not tested_092.stderr and result_092["status"] == "INSTALLED_BOUND_MISMATCH_CONTINUATION_092_PASS"
             and result_092["platform"] == "linux" and result_092["formal_acceptance"] is False
             and re.fullmatch(r"[a-f0-9]{64}", continuation_sha)
             and archive_091.read_bytes() == raw_091, "installed Linux 092 mismatch continuation failed")
        print(tested_092.stdout, end="")
        if "GITHUB_OUTPUT" in os.environ:
            with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8", newline="\n") as output:
                output.write("continuation_092_sha256=" + continuation_sha + "\n")
    if os.getenv("GITHUB_REF") == "refs/heads/work/w11-w13-installed-draft-bound-verification-093":
        archive_092 = Path(os.environ["RUNNER_TEMP"]) / "df-historical-draft-bound-092.zip"
        pin_092 = "71fb483960e4934159517517833ab47f07745e90033981f8c61843f04ea150cc"
        raw_092 = archive_092.read_bytes()
        need(len(raw_092) == 1088141 and sha256(raw_092).hexdigest() == pin_092,
             "093 historical contrast archive differs")
        old_workspace = root / "private-workspace-092"
        old_workspace.mkdir(mode=0o700)
        installer.consent_workspace(old_workspace, initialize=True)
        old_receipt = installer.install(old_workspace, raw_092, pin_092)
        old_label = "distillflow-personal-cloud@0.78.0"
        need(old_receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
             and old_receipt["workspace_relative_path"] == old_label and old_receipt["sha256"] == pin_092,
             "093 historical contrast installation receipt differs")
        try:
            tested_093 = run_python(TOOLS / "check_personal_cloud_draft_bound_verification_093.py",
                                    (installed, old_workspace / old_label, root), cwd=cwd,
                                    isolated=True, capture=True, timeout=230)
        except subprocess.CalledProcessError:
            raise RuntimeError("093 installed synthetic witness failed") from None
        result_093 = json.loads(tested_093.stdout)
        verification_sha = result_093.get("verification_sha256", "")
        need(not tested_093.stderr and result_093["status"] == "INSTALLED_DRAFT_BOUND_VERIFICATION_093_PASS"
             and result_093["platform"] == "linux" and result_093["formal_acceptance"] is False
             and re.fullmatch(r"[a-f0-9]{64}", verification_sha)
             and archive_092.read_bytes() == raw_092, "installed Linux 093 draft-bound verification failed")
        print(json.dumps({key: result_093[key] for key in
                          ("status", "platform", "formal_acceptance", "verification_sha256")}, sort_keys=True))
        if "GITHUB_OUTPUT" in os.environ:
            with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8", newline="\n") as output:
                output.write("verification_093_sha256=" + verification_sha + "\n")
    if os.getenv("DISTILLFLOW_LOCAL_REFERENCE_060") == "1":
        try:
            proof_060 = run_python(TOOLS / "check_personal_cloud_explicit_local_reference_060.py",
                                   (installed, root, os.environ["DISTILLFLOW_LOCAL_REFERENCE_BASELINE"],
                                    TOOLS / "bundle_installer.py"), cwd=cwd,
                                   isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            category = re.search(r"(?m)^RuntimeError: (REFERENCE_060_[A-Z_0-9]{3,75})$", exc.stderr or "")
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", exc.stderr or "")
            raise RuntimeError(category[1] if category else
                               "REFERENCE_060_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN")) from None
        need(not proof_060.stderr and json.loads(proof_060.stdout)["status"] ==
             "INSTALLED_EXPLICIT_LOCAL_REFERENCE_INPUT_PASS_060", "installed Linux 060 explicit local reference failed")
        print(proof_060.stdout, end="")
    if os.getenv("DISTILLFLOW_INTEGER_REVIEW_059") == "1":
        try:
            proof_059 = run_python(TOOLS / "check_personal_cloud_selected_integer_review_059.py",
                                   (installed, root, os.environ["DISTILLFLOW_INTEGER_REVIEW_BASELINE"],
                                    TOOLS / "bundle_installer.py"), cwd=cwd,
                                   isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            category = re.search(r"(?m)^RuntimeError: (INTEGER_059_[A-Z_0-9]{3,75})$", exc.stderr or "")
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", exc.stderr or "")
            raise RuntimeError(category[1] if category else
                               "INTEGER_059_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN")) from None
        need(not proof_059.stderr and json.loads(proof_059.stdout)["status"] ==
             "INSTALLED_SELECTED_INTEGER_DATA_REVIEW_PASS_059", "installed Linux 059 integer review failed")
        print(proof_059.stdout, end="")
    if os.getenv("DISTILLFLOW_DRAFT_HANDOFF_058") == "1":
        try:
            proof_058 = run_python(TOOLS / "check_personal_cloud_local_draft_handoff_058.py",
                                   (installed, root, os.environ["DISTILLFLOW_DRAFT_HANDOFF_BASELINE"],
                                    TOOLS / "bundle_installer.py"), cwd=cwd,
                                   isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            category = re.search(r"(?m)^RuntimeError: (DRAFT_058_[A-Z_0-9]{3,75})$", exc.stderr or "")
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", exc.stderr or "")
            raise RuntimeError(category[1] if category else
                               "DRAFT_058_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN")) from None
        need(not proof_058.stderr and json.loads(proof_058.stdout)["status"] ==
             "INSTALLED_LOCAL_DRAFT_HANDOFF_PASS_058", "installed Linux 058 draft handoff failed")
        print(proof_058.stdout, end="")
    if os.getenv("DISTILLFLOW_TASK_REVIEW_057") == "1":
        try:
            proof_057 = run_python(TOOLS / "check_personal_cloud_task_intent_review_057.py",
                                   (installed, root, os.environ["DISTILLFLOW_TASK_REVIEW_BASELINE"],
                                    TOOLS / "bundle_installer.py"), cwd=cwd,
                                   isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            category = re.search(r"(?m)^RuntimeError: (TEXT_057_[A-Z_0-9]{3,75})$", exc.stderr or "")
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", exc.stderr or "")
            raise RuntimeError(category[1] if category else
                               "TEXT_057_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN")) from None
        need(not proof_057.stderr and json.loads(proof_057.stdout)["status"] ==
             "INSTALLED_TASK_INTENT_CHANGE_REVIEW_PASS_057", "installed Linux 057 task review failed")
        print(proof_057.stdout, end="")
    scope = run_python(TOOLS / "check_personal_cloud_proposal_scope_review.py",
                       (installed / "preview" / "launch.py", root / "proposal-review-038"),
                       cwd=cwd, isolated=True, capture=True)
    need(not scope.stderr and json.loads(scope.stdout)["status"] == "INSTALLED_PROPOSAL_SCOPE_REVIEW_038",
         "installed Linux proposal-scope review did not pass")
    print(scope.stdout, end="")
    try:
        copy = run_python(TOOLS / "check_personal_cloud_proposal_review_copy.py",
                          (installed / "preview" / "launch.py", root / "proposal-copy-039", "--verify-receiver"),
                          cwd=cwd, isolated=True, capture=True)
    except subprocess.CalledProcessError as exc:
        category = re.search(r"(?m)^RuntimeError: (COPY_0(?:39|45)_[A-Z_0-9]{2,70})$", exc.stderr or "")
        raise RuntimeError(category[1] if category else "COPY_045_RECEIVER_UNCLASSIFIED") from None
    need(not copy.stderr and json.loads(copy.stdout)["status"] == "LINUX_REVIEW_COPY_REFUSED_039"
         and json.loads(copy.stdout)["receiver_045"]["status"] ==
         "INSTALLED_PROPOSAL_REVIEW_COPY_VERIFY_PASS_045",
         "installed Linux review-copy write refusal did not pass")
    print(copy.stdout, end="")
    # Exact isolated Linux launch, then an independently audited replay.
    # The marker and source path are synthetic, not an authorized database.
    marker = root / "linux-followup"
    marker.mkdir(mode=0o700)
    spec = marker / "edit-spec.json"
    spec.write_bytes(b"{}")
    output = cwd / "must-not-exist.json"
    arguments = ["preview", "--spec", str(spec), "--manifest-sha256", "a"*64,
                 "--out", str(output), "--expected-edit-intent-sha256", "b"*64,
                 "--retained-followup-task", "Goal: 检查另外的示例\r\nRequirement: Do 检查\r\nSuggestion: 保留"]
    observe = """
import os, runpy, sys
sys.argv = sys.argv[1:]
root = os.path.dirname(sys.argv[3]) + os.sep
seen = []
def watch(event, args):
    if event in ('subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn', 'sqlite3.connect') or (
            event == 'open' and isinstance(args[0], (bytes, str)) and os.fsdecode(args[0]).startswith(root)):
        seen.append(event)
        raise AssertionError('Linux FILE boundary')
sys.addaudithook(watch)
try:
    runpy.run_path(sys.argv[0], run_name='__main__')
finally:
    if seen:
        raise AssertionError('Linux FILE operation')
"""
    for prefix in ([], ["-c", observe]):
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", *prefix,
                               installed / "preview" / "launch.py", *arguments],
                              cwd=cwd, env={}, stdin=subprocess.DEVNULL, timeout=15, capture_output=True)
        need(proc.returncode == 2 and not proc.stdout and not list(cwd.iterdir())
             and json.loads(proc.stderr) == {"status":"HOLD","error":"EDIT_INTENT_PIN_UNAVAILABLE",
                                            "authorized_dispatch":False}
             and list(marker.iterdir()) == [spec] and spec.read_bytes() == b"{}",
             "Linux retained preview unexpectedly available")
    print(json.dumps({"status":"LINUX_RETAINED_PREVIEW_REFUSED_034",
                      "sha256":pin, "nonroot":True, "output_created":False,
                      "audited_python_launcher_project_open_db_or_spawn":0}, sort_keys=True))
    # Reuse the same installed package, isolated launcher and audit observer.
    sample = marker / "selected.py"
    public = b"def extract(value):\n    return value[0]\n"
    sample.write_bytes(public)
    args = ["select-preview", "--source", str(sample), "--sha256", sha256(public).hexdigest(),
            "--length", str(len(public)), "--project", "public037", "--symbol", "extract",
            "--task", "  保留空格  ", "--work", str(cwd / "picked")]
    for prefix in ([], ["-c", observe]):
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", *prefix,
                               installed / "preview" / "launch.py", *args],
                              cwd=cwd, env={}, stdin=subprocess.DEVNULL, timeout=15, capture_output=True)
        need(proc.returncode == 2 and not proc.stdout and not list(cwd.iterdir())
             and json.loads(proc.stderr) == {"status":"REJECTED", "reason":"WINDOWS_REQUIRED",
                                            "site_state":"NOT_STARTED", "authorized_dispatch":False,
                                            "prepared":False}
             and set(marker.iterdir()) == {spec, sample} and sample.read_bytes() == public
             and spec.read_bytes() == b"{}", "Linux selected preview unexpectedly available")
    print(json.dumps({"status":"LINUX_SELECTED_PREVIEW_REFUSED_037", "sha256":pin, "nonroot":True,
                      "output_created":False, "audited_python_launcher_project_open_db_or_spawn":0},
                     sort_keys=True))
    if os.getenv("GITHUB_REF") == "refs/heads/work/w06-w12-installed-selected-task-preview-075":
        from check_personal_cloud_selected_task_preview_075 import linux_refusal
        boundary_075 = linux_refusal(installed, root)
        need(boundary_075["status"] == "INSTALLED_LINUX_SELECTED_TASK_PREVIEW_REFUSED_075"
             and boundary_075["audit_no_bind_or_spawn"] is True
             and boundary_075["audit_no_selected_read"] is True
             and boundary_075["nonroot"] is True and boundary_075["formal_acceptance"] is False,
             "installed Linux selected-task browser boundary failed")
        print(json.dumps(boundary_075, sort_keys=True))
    panel_check = os.getenv("DISTILLFLOW_LINUX_WORKSPACE_PREVIEW")
    if panel_check in ("46", "47"):
        refuse_recover = subprocess.run([sys.executable, "-I", "-B", "-S",
                         installed / "preview" / "launch.py", "fixture-resume-recovery",
                         "--root", cwd, "--transaction-id", "0" * 32, "--intent-sha256", "0" * 64],
                         cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        need(refuse_recover.returncode == 2 and not (refuse_recover.stdout and refuse_recover.stderr)
             and json.loads(refuse_recover.stdout or refuse_recover.stderr)["status"] == "HOLD"
             and not list(cwd.iterdir()), "Linux installed 046 recovery was not refused")
        print(json.dumps({"status":"LINUX_INSTALLED_RESUME_REFUSED_046",
                          "nonroot":os.geteuid() != 0, "no_file_created":True}, sort_keys=True))
    if panel_check in ("1", "29", "32", "40", "43", "44", "46", "47"):
        need("workspace" in help_result.stdout and "distillflow/workspace_preview.py" in bodies,
             "installed workspace entry is missing")
        launcher = str(installed / "preview" / "launch.py")
        # First use the user's exact command. Then independently observe the
        # same installed launcher in runpy; refusal precedes any helper or bind.
        audit = """
import runpy, sys
sys.argv = sys.argv[1:]
seen = []
def watch(event, args):
    if event in ("socket.bind", "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"):
        seen.append(event)
        raise AssertionError("workspace Linux boundary")
sys.addaudithook(watch)
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    if seen:
        raise AssertionError("launcher attempted a forbidden operation")
"""
        modes = ([], ["--half"]) if panel_check in ("29", "32", "40", "43", "44", "46", "47") else ([],)
        if panel_check in ("32", "40", "43", "44", "46", "47"):
            modes += (["--research"],)
        if panel_check in ("40", "43", "44", "46", "47"):
            modes += (["--half", "--shadow"],)
        if panel_check in ("43", "44", "46", "47"):
            modes += (["--half", "--pinned-data"],)
        if os.getenv("GITHUB_REF") in ("refs/heads/work/w11-installed-pinned-integer-pilot-074", "refs/heads/work/w12-first-task-explicit-result-keep-072", "refs/heads/work/w06-w12-installed-selected-task-preview-075"):
            modes += (["--integer-pilot-074"],)
        if panel_check in ("44", "46", "47"):
            modes += (["--review-result", "--file", str(cwd / "synthetic-result-absent.json"),
                       "--sha256", "0"*64],)
        if panel_check == "47":
            for prefix in ([], ["-c", audit]):
                first_task_proc = subprocess.run([sys.executable, "-I", "-B", "-S", *prefix, launcher,
                                        "first-task", "--workdir", str(cwd)],
                                       cwd=cwd, env={}, stdin=subprocess.DEVNULL, timeout=15,
                                       capture_output=True)
                need(first_task_proc.returncode == 2 and not first_task_proc.stdout and
                     first_task_proc.stderr.strip() == b"FIRST_TASK_WORKDIR_HOLD" and not list(cwd.iterdir()),
                     "Linux installed first task launched or changed directory")
            print(json.dumps({"status":"LINUX_INSTALLED_FIRST_TASK_REFUSED_047",
                              "nonroot":os.geteuid() != 0, "observed_bind_or_spawn":0,
                              "no_file_created":True}, sort_keys=True))
        for mode in modes:
            for prefix in ([], ["-c", audit]):
                proc = subprocess.run([sys.executable, "-I", "-B", "-S", *prefix, launcher, "workspace", *mode],
                                      cwd=cwd, env={}, stdin=subprocess.DEVNULL, timeout=15,
                                      capture_output=True)
                need(proc.returncode == 2 and not proc.stdout and
                     proc.stderr.strip() == b"WORKSPACE_WINDOWS_ONLY" and not list(cwd.iterdir()),
                     "unexpected Linux workspace side effect or response")
        need(stat.S_IMODE(workspace.stat().st_mode) == 0o700 and
             receipt_file.read_bytes() == saved_receipt and
             all((installed / name).read_bytes() == body for name, body in bodies.items()),
             "installed bundle or private workspace changed")
        print(json.dumps({"status": "INSTALLED_LINUX_WORKSPACE_UNAVAILABLE_AS_REQUIRED",
                          "sha256": pin, "candidate_commit": os.environ["GITHUB_SHA"],
                          "package": LABEL, "nonroot": True, "clean_builds_equal": True,
                          "tamper_and_reinstall_denied": True, "help_pass": True,
                          "observed_launcher_python_bind_or_spawn": 0,
                          "exact_and_audited_workspace_modes": [mode if not mode or mode[0] != "--review-result"
                                                               else ["--review-result"] for mode in modes],
                          "linux_browser": "not_run"}, sort_keys=True))
        if panel_check == "1":
            if "GITHUB_OUTPUT" in os.environ:
                with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8", newline="\n") as output:
                    output.write("bundle_sha256=" + pin + "\n")
            return
    rt = run_python(
        TOOLS / "check_personal_cloud_rt_review.py",
        (installed, root, os.environ["GITHUB_SHA"], pin), cwd=root, isolated=True, capture=True,
    )
    rt_receipt = json.loads(rt.stdout)
    need(rt_receipt["status"] == "INSTALLED_RT_REVIEW_PASS" and
         rt_receipt["linux_nonroot"] is True and rt_receipt["bundle_sha256"] == pin,
         "Linux installed RT review did not pass")
    print(rt.stdout, end="")
    w08 = run_python(TOOLS / "check_personal_cloud_w08.py", (installed, root),
                     cwd=root, isolated=True, capture=True)
    need(json.loads(w08.stdout)["status"] == "W08_INSTALLED_SYNTHETIC_PUBLICATION_PASS",
         "Linux synthetic publication did not pass")
    print(w08.stdout, end="")
    restart = run_python(TOOLS / "check_personal_cloud_shared_memory_restart.py",
                         ("check", installed, os.environ["GITHUB_SHA"], pin, root),
                         cwd=root, isolated=True, capture=True)
    restart_report = json.loads(restart.stdout)
    need(restart_report["status"] == "INSTALLED_SYNTHETIC_RESTART_PASS" and
         restart_report["bundle_sha256"] == pin,
         "Linux synthetic restart continuity did not pass")
    print(restart.stdout, end="")
    try:
        context = run_python(TOOLS / "check_personal_cloud_published_context.py",
                             (installed, root, os.environ["GITHUB_SHA"], pin),
                             cwd=cwd, isolated=True, capture=True)
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            print(exc.stdout, end="")
        raise
    print(context.stdout, end="")
    observed = json.loads(context.stdout)
    need(not context.stderr and observed["status"] == "INSTALLED_W08_PUBLISHED_CONTEXT_PASS" and
         observed["finite_checked"] == "W08_LIVE_VALIDITY_031" and
         observed["candidate_commit"] == os.environ["GITHUB_SHA"] and
         observed["bundle_sha256"] == pin and observed["linux_nonroot"] is True,
         "Linux installed published-context proof failed")
    try:
        context = run_python(TOOLS / "check_personal_cloud_restart_context.py",
                             (installed, root, os.environ["GITHUB_SHA"], pin),
                             cwd=cwd, isolated=True, capture=True)
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            print(exc.stdout, end="")
        raise
    print(context.stdout, end="")
    observed = json.loads(context.stdout)
    need(not context.stderr and observed["status"] == "INSTALLED_W08_RESTART_CONTEXT_PASS" and
         observed["candidate_commit"] == os.environ["GITHUB_SHA"] and
         observed["bundle_sha256"] == pin and observed["linux_nonroot"] is True,
         "Linux installed restart-context proof failed")
    if os.getenv("DISTILLFLOW_RECOVERY_048") == "1":
        restage_050 = os.getenv("DISTILLFLOW_RESTAGE_050") == "1"
        continue_055 = os.getenv("DISTILLFLOW_CONTINUE_055") == "1"
        need(not continue_055 or restage_050, "055 requires installed 050 producer proof")
        try:
            recovery_048 = run_python(TOOLS / "check_personal_cloud_suspension_recovery_048.py",
                                      (installed, root / "suspension-048",
                                       *(["--restage-050"] if restage_050 else []),
                                       *(["--continue-055"] if continue_055 else [])), cwd=cwd,
                                      isolated=True, capture=True,
                                      timeout=210 if continue_055 else 165 if restage_050 else 120)
        except subprocess.CalledProcessError as exc:
            safe = re.search(r"(?m)^RuntimeError: ((?:RECOVERY_048|RESTAGE_050)_[A-Z_0-9]{3,75})$", exc.stderr or "")
            raise RuntimeError(safe[1] if safe else "RECOVERY_048_UNCLASSIFIED") from None
        need(not recovery_048.stderr and json.loads(recovery_048.stdout)["status"] ==
             "INSTALLED_RESTRICTED_SUSPENSION_RECOVERY_PASS_048", "installed Linux 048 recovery failed")
        if restage_050:
            need(json.loads(recovery_048.stdout).get("restage_050", {}).get("status") ==
                 "INSTALLED_PAUSED_WORK_RESTAGE_PASS_050", "installed Linux 050 restage failed")
        if continue_055:
            need(json.loads(recovery_048.stdout)["restage_050"].get("continuation_055", {}).get("status") ==
                 "INSTALLED_PAUSED_CONTEXT_CONTINUATION_PASS_055", "installed Linux 055 continuation failed")
        print(recovery_048.stdout, end="")
    if os.getenv("DISTILLFLOW_TASK_TEXT_056") == "1":
        try:
            proof_056 = run_python(TOOLS / "check_personal_cloud_selected_task_text_056.py",
                                   (installed, root, os.environ["DISTILLFLOW_TASK_TEXT_BASELINE"],
                                    TOOLS / "bundle_installer.py"), cwd=cwd,
                                   isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            category = re.search(r"(?m)^RuntimeError: (TEXT_056_[A-Z_0-9]{3,75})$", exc.stderr or "")
            kind = re.search(r"(?m)^(FileNotFoundError|KeyError|TypeError|ValueError|OSError|PermissionError|JSONDecodeError):", exc.stderr or "")
            raise RuntimeError(category[1] if category else
                               "TEXT_056_UNCLASSIFIED_" + (kind[1].upper() if kind else "UNKNOWN")) from None
        need(not proof_056.stderr and json.loads(proof_056.stdout)["status"] ==
             "INSTALLED_SELECTED_TASK_TEXT_PASS_056", "installed Linux 056 task text failed")
        print(proof_056.stdout, end="")
    if os.getenv("DISTILLFLOW_REFERENCE_051") == "1":
        try:
            reference = run_python(TOOLS / "check_personal_cloud_machine_reference_051.py", (installed, root / "reference-051"),
                                   cwd=cwd, isolated=True, capture=True)
        except subprocess.CalledProcessError as exc:
            code = re.search(r"(?m)^RuntimeError: (REFERENCE_051_[A-Z_0-9]{3,75})$", exc.stderr or "")
            raise RuntimeError(code[1] if code else "REFERENCE_051_UNCLASSIFIED") from None
        need(not reference.stderr and json.loads(reference.stdout)["status"] ==
             "INSTALLED_MACHINE_REFERENCE_PREPARE_PASS_051", "Linux 051 reference preparation failed")
        print(reference.stdout, end="")
    if os.getenv("DISTILLFLOW_REFERENCE_054") == "1":
        try:
            pair = run_python(TOOLS / "check_personal_cloud_two_turn_reference_054.py",
                              (installed, root / "reference-054"), cwd=cwd,
                              isolated=True, capture=True, timeout=120)
        except subprocess.CalledProcessError as exc:
            code = re.search(r"(?m)^RuntimeError: (REFERENCE_054_[A-Z_0-9]{3,75})$", exc.stderr or "")
            raise RuntimeError(code[1] if code else "REFERENCE_054_UNCLASSIFIED") from None
        need(not pair.stderr and json.loads(pair.stdout)["status"] ==
             "INSTALLED_TWO_TURN_REFERENCE_PASS_054", "Linux 054 two-turn reference failed")
        print(pair.stdout, end="")
    handoff = run_python(TOOLS / "check_personal_cloud_w09.py",
                         (installed, root, os.environ["GITHUB_SHA"], pin),
                         cwd=root, isolated=True, capture=True)
    handoff_report = json.loads(handoff.stdout)
    need(handoff_report["status"] == "INSTALLED_W09_SYNTHETIC_HANDOFF_PASS" and
         handoff_report["fixture_evaluations"] == 1,
         "Linux synthetic handoff/reopen did not pass")
    print(handoff.stdout, end="")
    review = run_python(TOOLS / "check_personal_cloud_w11.py", (installed,),
                        cwd=root, isolated=True, capture=True)
    need(json.loads(review.stdout)["status"] == "INSTALLED_W11_SYNTHETIC_REVIEW_PASS",
         "Linux synthetic evidence review did not pass")
    print(review.stdout, end="")
    try:
        half = run_python(TOOLS / "check_personal_cloud_half_transaction.py",
                          (installed, root, os.environ["GITHUB_SHA"], pin),
                          cwd=cwd, isolated=True, capture=True)
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            print(exc.stdout, end="")
        raise
    print(half.stdout, end="")
    observed = json.loads(half.stdout)
    need(not half.stderr and observed["status"] == "INSTALLED_PORTABLE_HALF_DECISION_PASS"
         and observed["candidate_commit"] == os.environ["GITHUB_SHA"]
         and observed["bundle_sha256"] == pin and observed["linux_nonroot"] is True
         and observed["windows_transaction"] == "not_run" and observed["release"] is False,
         "Linux installed portable half decision proof failed")
    l0 = run_python(TOOLS / "check_personal_cloud_w10.py", (installed,),
                    cwd=root, isolated=True, capture=True)
    need(json.loads(l0.stdout)["status"] == "INSTALLED_W10_LOCAL_ASSET_REUSE_PASS",
         "Linux local historical fixture reuse did not pass")
    print(l0.stdout, end="")
    try:
        task = run_python(TOOLS / "check_personal_cloud_task_reuse.py",
                          (installed, root, os.environ["GITHUB_SHA"], pin),
                          cwd=cwd, isolated=True, capture=True)
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            print(exc.stdout, end="")
        raise
    print(task.stdout, end="")
    observed = json.loads(task.stdout)
    need(not task.stderr and observed["status"] == "INSTALLED_W10_TASK_REUSE_PASS"
         and observed["candidate_commit"] == os.environ["GITHUB_SHA"]
         and observed["bundle_sha256"] == pin and observed["linux_nonroot"] is True
         and observed["formal_acceptance"] is False,
         "Linux task-bound local reuse proof failed")
    workspace = run_python(TOOLS / "check_personal_cloud_w12.py", (installed, root),
                           cwd=root, isolated=True, capture=True)
    need(json.loads(workspace.stdout)["status"] == "INSTALLED_W12_METADATA_PROJECTION_PASS",
         "Linux workspace read-only metadata did not pass")
    print(workspace.stdout, end="")
    doctor = run_python(TOOLS / "check_personal_cloud_doctor.py", (installed, root),
                        cwd=root, isolated=True, capture=True)
    need(json.loads(doctor.stdout)["status"] == "INSTALLED_W14_DOCTOR_PASS",
         "Linux installed doctor check did not pass")
    print(doctor.stdout, end="")
    try:
        interactive = run_python(TOOLS / "check_personal_cloud_handoff_review.py",
                                 (installed, root, os.environ["GITHUB_SHA"], pin),
                                 cwd=root, isolated=True, capture=True)
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            print(exc.stdout, end="")
        raise
    print(interactive.stdout, end="")
    if os.getenv("GITHUB_REF") == "refs/heads/work/w06-w09-installed-confirmed-handoff-result-readback-077":
        try:
            tested_077 = run_python(TOOLS / "check_personal_cloud_handoff_result_readback_077.py",
                                    (installed, root, os.environ["GITHUB_SHA"], pin), cwd=cwd, isolated=True, capture=True, timeout=150)
        except subprocess.CalledProcessError as exc:
            try:
                tag_077 = json.loads(exc.stdout or "").get("reason", "")
            except (ValueError, AttributeError, TypeError):
                tag_077 = ""
            raise RuntimeError(tag_077 if isinstance(tag_077, str) and re.fullmatch(r"REVIEW_[A-Z_0-9]{4,70}", tag_077)
                               else "UNCLASSIFIED_077") from None
        result_077 = json.loads(tested_077.stdout)
        need(not tested_077.stderr and result_077["status"] == "INSTALLED_W09_CONFIRMED_HANDOFF_RESULT_READBACK_PASS_077"
             and result_077["candidate_commit"] == os.environ["GITHUB_SHA"] and result_077["bundle_sha256"] == pin,
             "INSTALLED_LINUX_W09_HANDOFF_RESULT_READBACK_077_BINDING")
        print(tested_077.stdout, end="")
    observed = json.loads(interactive.stdout)
    need(not interactive.stderr and observed["status"] == "INSTALLED_W12_INTERACTIVE_HANDOFF_REVIEW_PASS"
         and observed["candidate_commit"] == os.environ["GITHUB_SHA"] and observed["bundle_sha256"] == pin
         and observed["fallback"]["status"] == "INSTALLED_W09_BOUNDED_FALLBACK_PASS"
         and observed["fallback"]["result_readback"] == "INSTALLED_W09_RETAINED_OUTCOME_033"
         and observed["fallback"]["installed_module_counters_and_faults"]["lost_ack"]["status"]
             == "RETAINED_RESULT_VERIFIED"
         and observed["fallback"]["release"] is False,
         "Linux installed interactive handoff review did not pass")
    precise = run_python(TOOLS / "check_personal_cloud_w09_precise_history.py",
                         (installed, root, os.environ["GITHUB_SHA"], pin,
                          Path(os.environ["DISTILLFLOW_W09_REPAIR_BASELINE"]),
                          Path(os.environ["DISTILLFLOW_W09_COMMIT_BASELINE"])),
                         cwd=root, isolated=True, capture=True)
    need(json.loads(precise.stdout)["status"] == "INSTALLED_W09_PRECISE_HISTORY_PASS",
         "Linux exact W09 history proof did not pass")
    print(precise.stdout, end="")
    print(json.dumps({"status": "LINUX_PREVIEW_BUNDLE_CHECKS_PASSED", "sha256": pin,
                      "bytes": len(first), "files": len(bodies),
                      "clean_builds_equal": True, "installer_verified": True,
                      "installed_standard_user": True, "tamper_rejected": True,
                      "reinstall_refused": True, "installed_launcher_help": True,
                      "windows_native_file_preview": "not_exercised_here"}, sort_keys=True))
    if "GITHUB_OUTPUT" in os.environ:
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8", newline="\n") as output:
            output.write("bundle_sha256=" + pin + "\n")


def windows_proof(root):
    pin = os.environ.get("EXPECTED_BUNDLE_SHA256", "")
    need(re.fullmatch(r"[a-f0-9]{64}", pin), "Linux job did not produce a valid SHA-256")
    raw = build(root / "clean-windows" / "preview.zip")
    need(sha256(raw).hexdigest() == pin, "Windows build differs from Linux SHA-256")
    bodies = checked_bodies(raw, pin)
    stage = root / "verified-stage"
    stage.mkdir()
    for name, body in sorted(bodies.items()):
        leaf = stage.joinpath(*name.split("/"))
        leaf.parent.mkdir(parents=True, exist_ok=True)
        with leaf.open("xb") as stream:
            stream.write(body)
    cwd = root / "outside-checkout"
    cwd.mkdir()
    run_python(TOOLS / "smoke_personal_cloud_windows.py", ("--stage", stage),
               cwd=cwd, isolated=True)
    print(json.dumps({"status": "WINDOWS_VERIFIED_STAGING_SMOKE_PASSED",
                      "sha256": pin, "bytes": len(raw), "files": len(bodies),
                      "staging": True, "windows_install": "not_run",
                      "owner_machine_acceptance": "not_run"}, sort_keys=True))


def main():
    need(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 11, 9),
         "proof requires CPython 3.11.9")
    modes = {"linux": ("linux", linux_proof), "windows": ("win32", windows_proof)}
    need(len(sys.argv) == 2 and sys.argv[1] in modes, "specify linux or windows")
    platform, proof = modes[sys.argv[1]]
    need(sys.platform == platform, "requested proof must run on its native platform")
    with tempfile.TemporaryDirectory(prefix="df-cloud-ci-") as tmp:
        root = Path(tmp).resolve()
        need(root != REPO and REPO not in root.parents, "proof must run outside the checkout")
        proof(root)


if __name__ == "__main__":
    main()
