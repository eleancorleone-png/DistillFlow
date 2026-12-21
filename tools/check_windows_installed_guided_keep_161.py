"""One installed ordinary Windows guided retain and scoped occupied refusal."""
import base64
import ctypes
import os
from pathlib import Path
import re
from types import SimpleNamespace

BASE = "3650d39bcc03ea83a9cf5e76a0f655c6d1a627ab"
LABEL = "distillflow-personal-cloud@0.91.0"
INSTALLER = "792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32"
TASK = (b"Goal: Count synthetic lantern tags.\r\nRequirement: Keep the west stack.\r\n"
        b"Requirement: Keep the north stack last.\r\nInference: Leave this out.\r\n")


def worker(a, here, phase, *, candidate=BASE, after_keep=None):
    import check_installed_local_confirmed_intent_preview_120 as known
    need = known.need
    phase("SOURCE_ISOLATION")
    need(known.current_windows_sid(a.scratch) == a.sid and ctypes.windll.shell32.IsUserAnAdmin() == 0,
         "ORDINARY_SID")
    need(known.checkout_unavailable(a.checkout_probe), "CHECKOUT_DENIAL")

    phase("PINNED_INSTALLED_PACKAGE")
    installer, bundle = here / "bundle_installer.py", here / "candidate.zip"
    need(known.sha(installer.read_bytes()) == INSTALLER and known.sha(bundle.read_bytes()) == a.pin, "PINS")
    options = SimpleNamespace(installer=installer, bundle=bundle, sha256=a.pin,
                              package_label=LABEL, scratch=a.scratch)
    work, target = known.create_workspace(a.scratch, "installed-workspace", options)
    installed_before = known.capture(work)
    checked = known.exact_proc(known.launch(installer, "verify-installed", bundle, "--sha256", a.pin,
                                          "--workspace", work, cwd=a.scratch), 0)
    need(checked["status"] == "INSTALLED_TREE_MATCH" and checked["sha256"] == a.pin and
         checked["scope"] == "PINNED_PACKAGE_TREE_AT_CHECK_TIME" and
         checked["workspace_relative_path"] == LABEL and known.capture(work) == installed_before, "EXTERNAL_VERIFY")
    launcher = target / "preview" / "launch.py"
    provenance = known.row((target / "SOURCE-PROVENANCE.json").read_bytes())
    need(provenance["candidate_commit"] == candidate and provenance["schema"] == "DF-PERSONAL-CLOUD-SOURCE/2",
         "EXACT_PROVENANCE")

    phase("APPROVED_SYNTHETIC_SEED")
    inputs, caller, moved = (a.scratch / name for name in ("task-inputs", "caller", "moved"))
    for path in (inputs, caller, moved):
        path.mkdir()
    project = a.scratch / "selected-private-project"
    known.private(project, a.sid)
    task = known.put(inputs / "synthetic-task.txt", TASK)
    _, packet = known.byte_oracle(launcher, caller, task, TASK,
                                 expected_roles=("goal","confirmed","confirmed","inferred"))
    display = known.row(base64.b64decode(packet["instruction_request"]["original_b64"], validate=True))
    # Only create and save the draft. No old retain or verification binding
    # preview; the separately pinned materials below are still required.
    identity = known.staged_guided(launcher, caller, project, task, display)
    policy = known.canonical({"schema":"DF-INTEGER-REVIEW/1","target":"tally","signature":["n"],
                              "cases":[{"inputs":[3],"expected":5},{"inputs":[-4],"expected":-2}]}) + b"\n"
    materials = dict(zip(known.ROLES, (
        known.put(inputs / "baseline.txt", known.MATERIAL_SOURCE),
        known.put(inputs / "proposal.json", known.canonical({"before":"n + 7","after":"n + 2"}) + b"\n"),
        known.put(inputs / "policy.json", policy),
    )))
    pins = {role: known.sha(path.read_bytes()) for role, path in materials.items()}
    args = ["local-verify-result", "retain-current", "--directory", str(project), "--project-id", identity,
            *known.role_args(materials, pins, True)]
    result_path = project / known.KEEP_LEAF
    before = known.capture(a.scratch)
    phase("GUIDED_KEEP_ONE_CONSENT")
    with known.Guided(launcher, caller, args) as flow:
        verdict = flow.read()
        binding = verdict.get("binding_sha256")
        need(type(binding) is str and re.fullmatch(r"[0-9a-f]{64}", binding), "LIVE_BINDING")
        wanted = {"status":"LOCAL_CANDIDATE_MATCHED","schema":"DF-LOCAL-OFFLINE-DRAFT-DATA-RESULT/1",
                  "scope":known.SCOPE,"origin":"UNVERIFIED","binding_sha256":binding,
                  "project_id":identity,"current":"ORIGINAL",
                  "comparison":{"cases":known.case_rows(-2),"baseline_totals":{"matched":0,"mismatch":2},
                                "candidate_totals":{"matched":2,"mismatch":0}},
                  **dict.fromkeys(known.SAFETY,False)}
        need(verdict == wanted and not result_path.exists(), "EXACT_VERDICT_FIRST")
        prompt = flow.read()
        challenge = prompt.get("challenge")
        need(type(challenge) is str and re.fullmatch(r"[0-9a-f]{64}", challenge) and
             prompt == {"status":"CONFIRM_KEEP_LOCAL_VERIFY_RESULT","project_id":identity,"challenge":challenge} and
             not os.path.lexists(result_path) and known.capture(a.scratch) == before, "NO_WRITE_BEFORE_CONFIRM")
        # One bounded synthetic response to this process's observed prompt.
        flow.send("CONFIRM KEEP " + challenge)
        kept = flow.finish()
        need(kept.returncode == 0 and kept.stderr == b"" and kept.stdout ==
             known.canonical({"status":"LOCAL_VERIFY_RESULT_KEPT","project_id":identity}) + b"\n", "EXACT_KEEP")
    retained = result_path.read_bytes()
    after = known.capture(a.scratch)
    rel = result_path.relative_to(a.scratch).as_posix()
    project_rel = project.relative_to(a.scratch).as_posix()
    need(set(after) == set(before) | {rel} and all(after[k] == v for k,v in before.items()
         if k != project_rel) and known.row(retained)["result"] == verdict, "EXACT_ONE_RETAINED_LEAF")

    if after_keep is not None:
        return after_keep(a=a, known=known, phase=phase, launcher=launcher, caller=caller,
                          inputs=inputs, moved=moved, project=project, identity=identity,
                          original_binding=binding, result_path=result_path, original_result=retained)

    phase("OCCUPIED_REFUSAL")
    # Keep every material present and unchanged for this refusal; occupancy
    # must be the only designed difference from the accepted command.
    occupied = known.launch(launcher, *args, cwd=caller)
    known.keep_hold(occupied)
    need(known.capture(a.scratch) == after and result_path.read_bytes() == retained, "OCCUPIED_NO_OVERWRITE")

    phase("FRESH_ORIGINAL_READBACK")
    for idx, source in enumerate((task, *materials.values())):
        source.rename(moved / str(idx))
        need(not os.path.lexists(source), "OLD_INPUTS_ABSENT")
    before_open = known.capture(a.scratch)
    opened = known.exact_proc(known.launch(launcher, *known.open_keep(project, identity, True), cwd=caller), 0)
    need(opened == {"status":"LOCAL_VERIFY_RESULT_OPENED","project_id":identity,"current":"ORIGINAL",
                    "selected":"ORIGINAL","draft":packet,"result":verdict} and
         known.capture(a.scratch) == before_open, "EXACT_FRESH_READ")
    status = known.launch(launcher, *known.open_keep(project, identity), "--resume-status",
                          "--expected-binding-sha256", binding, cwd=caller)
    expected_status = {"schema":"DF-LOCAL-RESUME-STATUS/1","status":"LOCAL_RESUME_STATUS_ONLY",
                       "retained_result_binding":"MATCH","draft_status":"UNSENT","task_completion":"UNKNOWN"}
    need(status.returncode == 0 and status.stderr == b"" and status.stdout ==
         known.canonical(expected_status) + b"\n" and known.capture(a.scratch) == before_open and
         known.checkout_unavailable(a.checkout_probe), "EXACT_FRESH_STATUS")
    return dict(product_commit=BASE, package_sha256=a.pin, externally_verified=True, ordinary_sid=True,
                protected_checkout_denied=True, exact_verdict_first=True, fresh_prompt=True,
                no_write_before_confirmation=True, synthetic_confirmations=1, retained_leaf_count=1,
                prior_binding_preview=False, occupied_exit=2, occupied_no_overwrite=True,
                fresh_original_readback=True, fresh_resume_status=True, old_material_paths_absent=True)
