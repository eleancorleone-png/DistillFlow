"""One ordinary installed dual-result proof after an original and reviewed revision."""
import os
import re

BASE = "18fbd014da03462ac90aff3066825eeb1208245f"
LEAF = ".df-personal-offline-revision-1-verify-result.json"
METADATA = dict(schema="DF-LOCAL-RETAINED-REVISION-STATUS/1", status="LOCAL_RETAINED_REVISION_STATUS_ONLY",
                current="REVISION", draft_status="UNSENT", original_result_scope="ORIGINAL",
                revised_result_binding="MATCH", task_completion="UNKNOWN")


def after_revision(*, a, known, phase, launcher, caller, inputs, moved, project, identity,
                   original_binding, original_result, result_path, revision_path,
                   revision_bytes, review_pin):
    need = known.need
    phase("DISTINCT_REVISED_MATERIALS")
    original_draft_path = project / known.DRAFT_FILE
    original_draft = original_draft_path.read_bytes()
    old = known.row(original_result)
    revision = known.row(revision_bytes)
    need(old["result"]["current"] == "ORIGINAL" and old["result"]["project_id"] == identity and
         old["result"]["binding_sha256"] == original_binding and revision["review_sha256"] == review_pin,
         "ORIGINAL_AND_REVIEW_WITNESSED")
    files = {
        "baseline": b"def tally(n):\r\n    return n + 9\r\n",
        "proposal": known.canonical({"before":"n + 9","after":"n + 4"}) + b"\n",
        "policy": known.canonical({"schema":"DF-INTEGER-REVIEW/1","target":"tally","signature":["n"],
                                   "cases":[{"inputs":[3],"expected":7},{"inputs":[-4],"expected":0}]}) + b"\n",
    }
    material = {r: known.put(inputs / ("revision-result-" + r + ".txt"), files[r]) for r in known.ROLES}
    pins = {r: known.sha(files[r]) for r in known.ROLES}
    common = ["--directory",str(project),"--project-id",identity,
              "--expected-original-binding-sha256",original_binding,"--expected-review-sha256",review_pin]
    retain = ["local-verify-result","retain-reviewed-revision",*common,*known.role_args(material,pins,True)]
    new_leaf = project / LEAF
    before = known.capture(a.scratch)

    phase("ONE_REVISED_KEEP_CONSENT")
    with known.Guided(launcher,caller,retain) as flow:
        verdict=flow.read()
        binding=verdict.get("binding_sha256")
        need(type(binding) is str and re.fullmatch(r"[0-9a-f]{64}",binding) and
             binding != original_binding and binding != "0"*64, "DISTINCT_ACTUAL_RESULT_BINDING")
        expected = dict(status="LOCAL_CANDIDATE_MATCHED",schema="DF-LOCAL-OFFLINE-DRAFT-DATA-RESULT/1",
                        scope=known.SCOPE,origin="UNVERIFIED",binding_sha256=binding,
                        project_id=identity,current="REVISION",**dict.fromkeys(known.SAFETY,False),
                        comparison=dict(cases=[
                            dict(number=1,expected=7,baseline=dict(actual=12,status="mismatch"),
                                 candidate=dict(actual=7,status="matched")),
                            dict(number=2,expected=0,baseline=dict(actual=5,status="mismatch"),
                                 candidate=dict(actual=0,status="matched"))],
                            baseline_totals=dict(matched=0,mismatch=2),candidate_totals=dict(matched=2,mismatch=0)))
        need(verdict == expected and verdict["comparison"] != old["result"]["comparison"]
             and not os.path.lexists(new_leaf), "REVISED_VERDICT_FIRST")
        prompt=flow.read()
        challenge=prompt.get("challenge")
        need(type(challenge) is str and re.fullmatch(r"[0-9a-f]{64}",challenge) and
             prompt == dict(status="CONFIRM_KEEP_LOCAL_REVIEWED_REVISION_RESULT",
                            project_id=identity,challenge=challenge) and
             not os.path.lexists(new_leaf) and known.capture(a.scratch) == before, "NO_WRITE_BEFORE_CONFIRM")
        flow.send("CONFIRM KEEP " + challenge)
        kept=flow.finish()
        need(kept.returncode == 0 and kept.stderr == b"" and kept.stdout ==
             known.canonical(dict(status="LOCAL_REVIEWED_REVISION_RESULT_KEPT",project_id=identity))+b"\n", "EXACT_KEEP")

    new_raw=new_leaf.read_bytes()
    envelope=known.row(new_raw)
    workspace=envelope["workspace"]
    expected_roles=[[role,pins[role]] for role in known.ROLES]
    need(envelope["schema"] == "DF-LOCAL-REVIEWED-REVISION-VERIFY-KEEP/1" and
         envelope["original_binding_sha256"] == original_binding and
         envelope["original_record_sha256"] == known.sha(original_result) and
         envelope["review_sha256"] == review_pin and envelope["result"] == verdict and
         envelope["result_sha256"] == known.sha(known.canonical(verdict)+b"\n") and
         envelope["roles"] == expected_roles and workspace["current"] == "REVISION" and
         workspace["project"]["project_id"] == identity and
         workspace["revision_envelope_sha256"] == known.sha(known.canonical(revision)) and
         workspace["draft_sha256"] == revision["wire_sha256"], "EXACT_REVISED_ENVELOPE")
    retained_binding=known.sha(known.canonical(dict(domain="DF-LOCAL-OFFLINE-DRAFT-DATA-BINDING/1",
                                                       workspace=workspace,verification_roles=expected_roles)))
    after=known.capture(a.scratch)
    rel=new_leaf.relative_to(a.scratch).as_posix()
    project_rel=project.relative_to(a.scratch).as_posix()
    need(retained_binding == binding and set(after) == set(before)|{rel} and all(
         after[k] == old_value for k,old_value in before.items() if k != project_rel)
         and original_draft_path.read_bytes() == original_draft and result_path.read_bytes() == original_result
         and revision_path.read_bytes() == revision_bytes, "EXACT_ONE_NEW_RESULT_AND_OLD_BYTES")

    phase("OCCUPIED_REVISED_RESULT_REFUSAL")
    occupied=known.launch(launcher,*retain,cwd=caller)
    known.keep_hold(occupied)
    need(known.capture(a.scratch) == after and new_leaf.read_bytes() == new_raw, "OCCUPIED_NO_OVERWRITE")

    phase("FRESH_DUAL_METADATA")
    for role,path in material.items():
        path.rename(moved/("revised-evaluation-"+role))
        need(not os.path.lexists(path), "APP_INPUTS_ABSENT")
    before_reads=known.capture(a.scratch)
    open_args=["local-verify-result","open-reviewed-revision-result",*common,"--expected-revised-binding-sha256"]
    positive=known.launch(launcher,*open_args,binding,cwd=caller)
    need(positive.returncode == 0 and positive.stderr == b"" and
         positive.stdout == known.canonical(METADATA)+b"\n" and known.capture(a.scratch) == before_reads,
         "EXACT_FRESH_DUAL_METADATA")
    wrong=known.launch(launcher,*open_args,"0"*64,cwd=caller)
    known.keep_hold(wrong)
    need(known.capture(a.scratch) == before_reads,"WRONG_PIN_NO_WRITE")
    legacy=known.launch(launcher,*known.open_keep(project,identity),cwd=caller)
    known.keep_hold(legacy)
    need(known.capture(a.scratch) == before_reads and known.checkout_unavailable(a.checkout_probe),
         "LEGACY_DUAL_NO_WRITE")
    return dict(product_commit=BASE,package_sha256=a.pin,ordinary_sid=True,externally_verified=True,
                protected_checkout_denied=True,original_keep_confirmations=1,revision_confirmations=1,
                revised_keep_confirmations=1,no_write_before_revised_confirmation=True,
                revised_leaf_added=1,original_draft_and_revision_and_original_result_unchanged=True,
                distinct_logical_result=True,exact_reviewed_lineage=True,occupied_exit=2,occupied_no_overwrite=True,
                moved_evaluation_inputs=3,metadata=METADATA,wrong_pin_exit=2,legacy_dual_exit=2,
                metadata_reads_no_write=True)


def worker(a, here, phase):
    from check_windows_installed_retained_revision_164 import worker as prerequisites
    return prerequisites(a, here, phase, candidate=BASE, after_revision=after_revision)
