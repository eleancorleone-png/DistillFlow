"""Installed ordinary Windows witness: seed once, then two read-only status calls."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace

BASE = "9049702ffdd009c91ee09648d2f640dab4a3ce7e"
LABEL = "distillflow-personal-cloud@0.91.0"
INSTALLER = "792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32"
EXPECTED = {"schema":"DF-LOCAL-RESUME-STATUS/1", "status":"LOCAL_RESUME_STATUS_ONLY",
            "retained_result_binding":"MATCH", "draft_status":"UNSENT", "task_completion":"UNKNOWN"}
PHASE = "HOST"
REF158 = "refs/heads/work/w14-ordinary-windows-installed-resume-status-158"
REF160 = "refs/heads/work/w14-fixed-installer-native-resume-proof-160"
REF161 = "refs/heads/work/w14-ordinary-windows-guided-keep-161"
REF164 = "refs/heads/work/w14-ordinary-windows-revision-after-retained-original-164"
REF169 = "refs/heads/work/w14-ordinary-windows-same-session-review-revision-169"
REF171 = "refs/heads/work/w14-ordinary-windows-two-decision-revision-result-171"
REF187 = "refs/heads/work/w11-ordinary-installed-private-dual-reopen-187"
REF191 = "refs/heads/work/w14-unpublished-personal-kit-191"
REF = os.environ.get("GITHUB_REF")
TAG = {REF160: "DF160", REF161: "DF161", REF164: "DF164", REF169: "DF169", REF171: "DF171", REF187: "DF187", REF191:"DF191"}.get(REF, "DF158")


def set_phase(label):
    global PHASE
    PHASE = label


def need(ok, tag):
    if not ok:
        raise RuntimeError(tag)


def worker(a, here):
    global PHASE
    import check_installed_local_confirmed_intent_preview_120 as known
    import check_installed_local_result_registration_140 as prior
    PHASE = "SOURCE_ISOLATION"
    need(known.current_windows_sid(a.scratch) == a.sid and ctypes.windll.shell32.IsUserAnAdmin() == 0,
         "ORDINARY_SID")
    need(known.checkout_unavailable(a.checkout_probe), "CHECKOUT_DENIAL")
    PHASE = "PINNED_INSTALLED_PACKAGE"
    installer = here / "bundle_installer.py"
    bundle = here / "candidate.zip"
    need(known.sha(installer.read_bytes()) == INSTALLER and known.sha(bundle.read_bytes()) == a.pin, "PINS")
    options = SimpleNamespace(installer=installer, bundle=bundle, sha256=a.pin,
                              package_label=LABEL, scratch=a.scratch)
    work, target = known.create_workspace(a.scratch, "installed-workspace", options)
    before = known.capture(work)
    truth = known.exact_proc(known.launch(installer, "verify-installed", bundle, "--sha256", a.pin,
                                        "--workspace", work, cwd=a.scratch), 0)
    need(truth["status"] == "INSTALLED_TREE_MATCH" and truth["sha256"] == a.pin and
         truth["scope"] == "PINNED_PACKAGE_TREE_AT_CHECK_TIME" and
         truth["workspace_relative_path"] == LABEL and known.capture(work) == before, "EXTERNAL_VERIFY")
    launcher = target / "preview" / "launch.py"
    provenance = known.row((target / "SOURCE-PROVENANCE.json").read_bytes())
    need(provenance["candidate_commit"] == BASE and provenance["schema"] == "DF-PERSONAL-CLOUD-SOURCE/2",
         "EXACT_PROVENANCE")

    PHASE = "APPROVED_SYNTHETIC_SEED"
    inputs, caller, moved = (a.scratch / name for name in ("task-inputs", "caller", "moved"))
    for path in (inputs, caller, moved):
        path.mkdir()
    project = a.scratch / "selected-private-project"
    known.private(project, a.sid)
    old = known.put(inputs / "synthetic-task.txt", prior.ORIGINAL)
    policy = known.canonical({"schema":"DF-INTEGER-REVIEW/1", "target":"tally", "signature":["n"],
                              "cases":[{"inputs":[3],"expected":5},{"inputs":[-4],"expected":-2}]}) + b"\n"
    roles = dict(zip(known.ROLES, (known.put(inputs / "baseline.txt", known.MATERIAL_SOURCE),
                                  known.put(inputs / "proposal.json", known.canonical(
                                      {"before":"n + 7","after":"n + 2"}) + b"\n"),
                                  known.put(inputs / "policy.json", policy))))
    pins = {r: known.sha(p.read_bytes()) for r,p in roles.items()}
    identity, binding, original_binding = prior.seed(launcher, caller, project, old, None, roles, pins)
    need(binding == original_binding and re.fullmatch(r"[0-9a-f]{64}", binding) and binding != "0"*64,
         "INDEPENDENT_LIVE_BINDING")
    # These are run-owned synthetic input files; relocate before read-only open.
    for idx, source in enumerate((old, *roles.values())):
        source.rename(moved / str(idx))
        need(not os.path.lexists(source), "OLD_INPUTS_ABSENT")
    need(known.checkout_unavailable(a.checkout_probe), "CHECKOUT_STILL_DENIED")

    PHASE = "READ_ONLY_STATUS"
    before = known.capture(a.scratch)
    argv = [*known.open_keep(project, identity), "--resume-status", "--expected-binding-sha256"]
    good = known.launch(launcher, *argv, binding, cwd=caller)
    need(good.returncode == 0 and good.stderr == b"" and
         good.stdout == known.canonical(EXPECTED) + b"\n" and known.capture(a.scratch) == before, "EXACT_MINIMAL")
    bad = known.launch(launcher, *argv, "0"*64, cwd=caller)
    need(bad.returncode == 2 and bad.stdout == b"" and
         bad.stderr in (b"LOCAL_VERIFY_RESULT_HOLD\n", b"LOCAL_VERIFY_RESULT_HOLD\r\n") and
         known.capture(a.scratch) == before, "WRONG_PIN_HOLD")
    need(known.checkout_unavailable(a.checkout_probe), "CHECKOUT_DENIED_AT_EXIT")
    return dict(product_commit=BASE, package_sha256=a.pin, externally_verified=True, ordinary_sid=True,
                protected_checkout_denied=True, retained_binding_preexisting=True, positive=EXPECTED,
                wrong_pin_exit=2, wrong_pin_stdout_empty=True, wrong_pin_stderr="LOCAL_VERIFY_RESULT_HOLD",
                two_reads_workspace_unchanged=True)


def selected_outer191(a, here):
    import ctypes, stat
    from zipfile import ZipFile, ZIP_STORED
    from io import BytesIO
    import check_installed_local_confirmed_intent_preview_120 as known
    set_phase("SOURCE_ISOLATION")
    need(known.current_windows_sid(a.scratch)==a.sid and ctypes.windll.shell32.IsUserAnAdmin()==0
         and known.checkout_unavailable(a.checkout_probe),"ORDINARY_AND_DENIED")
    set_phase("OUTER_191_ADMISSION")
    path=here/"kit.zip"
    need(path.is_file() and not path.is_symlink() and path.stat().st_size==1357215,"OUTER_SIZE")
    raw=path.read_bytes()
    outer="49b39371598df04c89be99f8cbdee44e0782319aa1b3d64152f6ecac0a14533f"
    need(len(raw)==1357215 and known.sha(raw)==outer,"OUTER_PIN")
    pins={"INSTALL.md":(11197,"f0fb6421178db849dc0dc2b9b26a9d2e7a0935b66bb9b68f69e2b818afc19e32"),
          "bundle_installer.py":(28827,INSTALLER),
          "distillflow-product.zip":(1316012,"69cac0df070350a90902776a33d246fc941648189632a88ba282d51bac1a5d6c"),
          "kit-manifest.json":(715,"81960ee45dbf7090949f10bc41573d0b2ddb6a8e9f56569aaafe61b363bdf0a4")}
    with ZipFile(BytesIO(raw)) as z:
        rows=z.infolist()
        need(len(rows)==4 and {r.filename for r in rows}==pins.keys(),"OUTER_MEMBERS")
        payload={}
        for r in rows:
            n,h=pins[r.filename]
            need(r.orig_filename==r.filename and not r.is_dir() and stat.S_ISREG(r.external_attr>>16)
                 and r.compress_type==ZIP_STORED and r.file_size==n,"OUTER_MEMBER_SHAPE")
            data=z.read(r);need(len(data)==n and known.sha(data)==h,"OUTER_MEMBER_PIN")
            payload[r.filename]=data
    need(json.loads(payload["kit-manifest.json"])==dict(schema="DF-PERSONAL-CLOUD-INSTALL-KIT/1",
         candidate_commit="98b5e23a2026cab0dd3030f5fcfd6554865e98d8",
         candidate_tree="8ca0f5a3efeece17e9dad9b6a39730675a3eaccc",package_label=LABEL,
         inner_sha256=a.pin,kit_source_commit="667340fbf2f4ed71f6b2ab7900b12edb937f4953",
         members={n:dict(bytes=size,sha256=h) for n,(size,h) in pins.items() if n!="kit-manifest.json"}),"OUTER_MANIFEST")
    admitted=a.scratch/"admitted-exact-kit"
    admitted.mkdir(exist_ok=False)
    for n, data in payload.items():
        with (admitted/("candidate.zip" if n=="distillflow-product.zip" else n)).open("xb") as f:
            need(f.write(data)==len(data),"OUTER_EXTRACT")
    from check_windows_installed_two_decision_revision_result_171 import worker187
    result=worker187(a,admitted,set_phase)
    return dict(result,outer_four_members_verified=True,outer_sha256=outer)


def main():
    global PHASE
    p = argparse.ArgumentParser()
    p.add_argument("--scratch", type=Path, required=True)
    p.add_argument("--sid", required=True)
    p.add_argument("--pin", required=True)
    p.add_argument("--checkout-probe", type=Path, required=True)
    p.add_argument("--worker", action="store_true")
    a = p.parse_args()
    need(os.name == "nt" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_REF") in (REF158, REF160, REF161, REF164, REF169, REF171, REF187, REF191)
         and re.fullmatch(r"[a-f0-9]{64}", a.pin), "HOST")
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    receipt = a.scratch / "witness-receipt.json"
    if a.worker:
        try:
            if REF == REF191:
                row = selected_outer191(a,here)
            elif REF == REF187:
                from check_windows_installed_two_decision_revision_result_171 import worker187
                row = worker187(a, here, set_phase)
            elif REF == REF171:
                from check_windows_installed_two_decision_revision_result_171 import worker as two_decision
                row = two_decision(a, here, set_phase)
            elif REF == REF169:
                from check_windows_installed_same_session_review_revision_169 import worker as same_session
                row = same_session(a, here, set_phase)
            elif REF == REF164:
                from check_windows_installed_retained_revision_164 import worker as revision_worker
                row = revision_worker(a, here, set_phase)
            elif REF == REF161:
                from check_windows_installed_guided_keep_161 import worker as keep_worker
                row = keep_worker(a, here, set_phase)
            else:
                row = worker(a, here)
            code = 0
        except (Exception, KeyboardInterrupt):
            row = {"hold_phase": PHASE}
            code = 74
        with receipt.open("x", encoding="ascii") as stream:
            json.dump(row, stream, sort_keys=True)
        return code
    from private_job import supervise
    PHASE = "JOB"
    code, total, active = supervise(Path(__file__).resolve(), [*sys.argv[1:], "--worker"], 165,
                                    dict(os.environ), require_natural_zero=True)
    need(receipt.is_file() and receipt.stat().st_size <= 4096, "WORKER_RECEIPT")
    row = json.loads(receipt.read_text(encoding="ascii"))
    if code != 0:
        phase = row.get("hold_phase")
        PHASE = phase if phase in ("SOURCE_ISOLATION","PINNED_INSTALLED_PACKAGE",
                                   "APPROVED_SYNTHETIC_SEED","READ_ONLY_STATUS","GUIDED_KEEP_ONE_CONSENT",
                                   "OCCUPIED_REFUSAL","FRESH_ORIGINAL_READBACK","REVIEW_RETAINED_ORIGINAL",
                                   "WRONG_ORIGINAL_BINDING","ONE_EXPLICIT_REVISION_CONSENT","SECOND_RESULT_DECISION","FRESH_REVISED_METADATA",
                                   "PRIVATE_INSTALLED_ORIGIN","PRIVATE_WRONG_REVIEW_ZERO_READ","PRIVATE_EXACT_LOCAL_DUAL_READ","OUTER_191_ADMISSION","PRIVATE_ACTUAL_DUAL_CLI") else "WORKER_EXIT"
        raise RuntimeError("WORKER_HOLD")
    if REF in (REF187,REF191):
        need(active == 0 and total >= 8 and row.get("original_keep_confirmations") == 1
             and row.get("first_confirmations") == 1 and row.get("second_confirmations") == 1
             and row.get("result_exit") == 0
             and row.get("fake_exact_version_calls") == 1
             and all(row.get(key) is True for key in ("actual_installed_native_guard",
                                                      "four_completed_native_guard_closes", "wrong_review_zero_read",
                                                      "private_no_output", "same_originals", "no_provider")), "JOB")
        if REF==REF191:
            need(all(row.get(k) is True for k in ("outer_four_members_verified","actual_installed_dual_cli_preview","actual_cli_wrong_review_no_body","legacy_fixture_verified","terminal_fixture_only")),"OUTER_NATIVE_JOB")
        outcome = "PASS_ORDINARY_INSTALLED_PRIVATE_DUAL_CUSTODY"
    elif REF == REF171:
        good, declined = row["accepted"], row["declined"]
        need(active == 0 and total >= 16 and row.get("original_keep_confirmations") == 2
             and all(x["new_revision_count"] == 1 and x["first_confirmations"] == 1
                     and x["originals_unchanged"] and x["distinct_prompts_no_early_write"]
                     for x in (good, declined))
             and (good["exit"], good["second_confirmations"], good["new_revised_result_count"]) == (0,1,1)
             and (declined["exit"], declined["second_confirmations"], declined["new_revised_result_count"]) == (2,0,0),
             "JOB")
        outcome = "PASS_ORDINARY_INSTALLED_TWO_DECISION_REVISION_RESULT"
    elif REF == REF169:
        need(active == 0 and total >= 8 and row.get("new_revision_count") == 1
             and row.get("same_session_display_exact") is True
             and row.get("external_review_digest_input") is False
             and row.get("original_objects_unchanged") is True
             and row.get("wrong_original_binding_no_prompt_no_write") is True, "JOB")
        outcome = "PASS_ORDINARY_INSTALLED_SAME_SESSION_REVIEW_REVISION"
    elif REF == REF164:
        need(active == 0 and total >= 8 and row.get("new_revision_count") == 1
             and row.get("original_result_unchanged") is True
             and row.get("wrong_original_binding_no_prompt_no_write") is True, "JOB")
        outcome = "PASS_ORDINARY_INSTALLED_RETAINED_REVISION_WITNESS"
    elif REF == REF161:
        need(active == 0 and total >= 8 and row.get("fresh_original_readback") is True
             and row.get("retained_leaf_count") == 1 and row.get("occupied_no_overwrite") is True
             and row.get("fresh_resume_status") is True, "JOB")
        outcome = "PASS_ORDINARY_INSTALLED_GUIDED_KEEP_WITNESS"
    else:
        need(active == 0 and total >= 8 and row.get("two_reads_workspace_unchanged") is True, "JOB")
        outcome = "PASS_ORDINARY_INSTALLED_RESUME_STATUS_WITNESS"
    row.update(status=outcome, worker_exit=code,
               natural_active_zero=True, active_after_cleanup=active, native_job_total=total)
    print(TAG + "_CASES " + json.dumps(row, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Exception, KeyboardInterrupt):
        print(TAG + "_HOLD:" + PHASE, file=sys.stderr)
        sys.exit(74)
