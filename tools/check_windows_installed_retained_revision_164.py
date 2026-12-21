"""One ordinary installed revision after a single retained original."""
import os
import re

BASE = "fac16f03d3553d30b58fc203c8d190234794c581"
REVISION = (b"Goal: Count synthetic lantern tags.\r\nRequirement: Keep the north stack first.\r\n"
            b"Requirement: Keep the west stack last.\r\nInference: Leave this out.\r\n")
OPEN_STATUS = dict(schema="DF-LOCAL-REVISED-AFTER-RETAINED-ORIGINAL/1",
                   status="LOCAL_REVISED_DRAFT_STATUS_ONLY", current="REVISION",
                   draft_status="UNSENT", retained_result_scope="ORIGINAL",
                   revision_result_status="NOT_RETAINED", task_completion="UNKNOWN")


def after_keep(*, a, known, phase, launcher, caller, inputs, moved, project, identity,
               original_binding, result_path, original_result, after_revision=None):
    need = known.need
    original = project / known.DRAFT_FILE
    original_draft = original.read_bytes()
    revision = project / ".df-personal-offline-revision-1.json"
    revised = known.put(inputs / "explicit-synthetic-revision.txt", REVISION)
    pin = known.sha(REVISION)
    project_args = ["--directory", str(project), "--project-id", identity]
    source_args = ["--revised-source", str(revised), "--revised-source-sha256", pin]

    def args(verb, binding, *extra):
        return ["local-verify-result", verb, *project_args,
                "--expected-original-binding-sha256", binding, *extra]

    phase("REVIEW_RETAINED_ORIGINAL")
    before = known.capture(a.scratch)
    read = known.launch(launcher, *args("review-retained-original", original_binding, *source_args), cwd=caller)
    report = known.exact_proc(read, 0)
    report_pin = report.get("review_sha256")
    # Independent small oracle: explicit selected source bytes and four
    # fixture differences, not a second invocation of the product reviewer.
    from check_windows_installed_guided_keep_161 import TASK
    def byte_range(source, text):
        encoded = text.encode("ascii")
        start = source.index(encoded)
        return [[start, start+len(encoded)]]
    changes=[]
    for text, added in (("Keep the north stack first.", True), ("Keep the north stack last.", False),
                        ("Keep the west stack last.", True), ("Keep the west stack.", False)):
        changes.append(dict(text=text, change="added" if added else "removed",
                            baseline_ranges=[] if added else byte_range(TASK,text),
                            revised_ranges=byte_range(REVISION,text) if added else []))
    oracle = dict(status="LOCAL_DRAFT_INTENT_REVIEW", scope="LOCAL_CONSISTENCY_ONLY", origin="UNVERIFIED",
                  dispatch=False, execution_eligible=False, formal_acceptance=False, release=False,
                  inputs=dict(baseline_source_sha256=known.sha(TASK), revised_source_sha256=pin),
                  comparison=dict(literals=[], requirements=changes, source_bytes_changed=True,
                                  projected_content_changed=True))
    expected_review_pin = known.sha(known.canonical(oracle) + b"\n")
    need(expected_review_pin == "09a1b3cebd294b1af5de50bcb481e0db8206aaa32d251c1252fe3bba2a6969d1"
         and report == dict(status="LOCAL_REVISION_AFTER_RETAINED_ORIGINAL_REVIEW",
                            review=oracle, review_sha256=expected_review_pin) and
         not os.path.lexists(revision) and known.capture(a.scratch) == before, "EXACT_REVIEW_NO_WRITE")
    retain_args = (*source_args, "--review-sha256", report_pin)

    if after_revision is None:
        phase("WRONG_ORIGINAL_BINDING")
        need(original_binding != "0"*64, "DISTINCT_WRONG_BINDING")
        wrong = known.launch(launcher, *args("revise-retained-original", "0"*64, *retain_args), cwd=caller)
        known.keep_hold(wrong)
        need(not os.path.lexists(revision) and known.capture(a.scratch) == before, "WRONG_BINDING_NO_PROMPT_NO_WRITE")

    phase("ONE_EXPLICIT_REVISION_CONSENT")
    with known.Guided(launcher, caller, args("revise-retained-original", original_binding, *retain_args)) as flow:
        prompt = flow.read()
        challenge = prompt.get("challenge")
        need(type(challenge) is str and re.fullmatch(r"CONFIRM REVISION [0-9a-f]{64}",challenge) and
             prompt == {"status":"CONFIRM_LOCAL_DRAFT_REVISION","project_id":identity,
                        "scope":"LOCAL_CONSISTENCY_ONLY","revised_source_sha256":pin,
                        "review_sha256":report_pin,"challenge":challenge,"timeout_seconds":60} and
             not os.path.lexists(revision) and known.capture(a.scratch) == before, "REVISION_PROMPT_NO_WRITE")
        flow.send(challenge)
        confirmed = known.exact_proc(flow.finish(), 0)
    revision_bytes = revision.read_bytes()
    row = known.row(revision_bytes)
    need(confirmed == {"status":"LOCAL_DRAFT_REVISION_RETAINED","project_id":identity,
                       "scope":"LOCAL_CONSISTENCY_ONLY","draft_sha256":row["wire_sha256"],
                       "revised_source_sha256":pin,"review_sha256":report_pin,
                       "retained_original_preserved":True} and row["revised_source_sha256"] == pin and
         row["review_sha256"] == report_pin, "EXACT_REVISION_RECEIPT")
    rel = revision.relative_to(a.scratch).as_posix()
    project_rel = project.relative_to(a.scratch).as_posix()
    after = known.capture(a.scratch)
    need(set(after) == set(before)|{rel} and all(after[k] == value for k,value in before.items()
         if k != project_rel) and original.read_bytes() == original_draft and
         result_path.read_bytes() == original_result, "ONE_NEW_REVISION_OLD_BYTES_UNCHANGED")

    if after_revision is not None:
        return after_revision(a=a, known=known, phase=phase, launcher=launcher, caller=caller,
                              inputs=inputs, moved=moved, project=project, identity=identity,
                              original_binding=original_binding, original_result=original_result,
                              result_path=result_path, revision_path=revision, revision_bytes=revision_bytes,
                              review_pin=report_pin)

    phase("FRESH_REVISED_METADATA")
    revised.rename(moved / "saved-revision-source")
    need(not os.path.lexists(revised), "REVISED_INPUT_ABSENT")
    before_open = known.capture(a.scratch)
    opened = known.launch(launcher, *args("open-revised-after-retained", original_binding), cwd=caller)
    need(opened.returncode == 0 and opened.stderr == b"" and opened.stdout == known.canonical(OPEN_STATUS) + b"\n"
         and known.capture(a.scratch) == before_open and known.checkout_unavailable(a.checkout_probe)
         and result_path.read_bytes() == original_result and revision.read_bytes() == revision_bytes,
         "FRESH_REVISED_METADATA_NO_WRITE")
    return dict(product_commit=BASE, package_sha256=a.pin, ordinary_sid=True, externally_verified=True,
                protected_checkout_denied=True, original_keep_confirmations=1, actual_review_no_write=True,
                wrong_original_binding_exit=2, wrong_original_binding_no_prompt_no_write=True,
                revision_confirmations=1, new_revision_count=1, original_result_unchanged=True,
                original_draft_unchanged=True, revised_source_absent=True, metadata=OPEN_STATUS)


def worker(a, here, phase, *, candidate=BASE, after_revision=None):
    from check_windows_installed_guided_keep_161 import worker as prerequisites
    return prerequisites(a, here, phase, candidate=candidate,
                         after_keep=lambda **context: after_keep(**context, after_revision=after_revision))
