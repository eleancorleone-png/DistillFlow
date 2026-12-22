"""Hosted synthetic witness of two distinct decisions in one installed process."""
import os
from pathlib import Path
import re
from types import SimpleNamespace

from check_windows_installed_retained_revision_164 import REVISION, OPEN_STATUS

BASE = "1c590c8f3575bff0c8ededb3bd8f9b937b46fd4f"
CUSTODY187_SOURCE = "98b5e23a2026cab0dd3030f5fcfd6554865e98d8"
LEAF = ".df-personal-offline-revision-1-verify-result.json"
DISPLAY = "bbbb9284333c95cdd84d653124a0c799c465faf3531e3cd259216482ec43fd00"
REVIEW = "09a1b3cebd294b1af5de50bcb481e0db8206aaa32d251c1252fe3bba2a6969d1"
DUAL_STATUS = dict(schema="DF-LOCAL-RETAINED-REVISION-STATUS/1",
                   status="LOCAL_RETAINED_REVISION_STATUS_ONLY", current="REVISION",
                   draft_status="UNSENT", original_result_scope="ORIGINAL",
                   revised_result_binding="MATCH", task_completion="UNKNOWN")


def file_id(path):
    f = path.lstat()
    return (f.st_dev, f.st_ino, f.st_size, f.st_mtime_ns, f.st_ctime_ns)


def after_keep(*, accept_result, a, known, phase, launcher, caller, inputs, moved, project,
               identity, original_binding, result_path, original_result, reopen_receipt=False,
               private_probe=None):
    need = known.need
    phase("REVIEW_RETAINED_ORIGINAL")
    original = project / known.DRAFT_FILE
    old_draft, old_id = original.read_bytes(), (file_id(original), file_id(result_path))
    revision_path = project / ".df-personal-offline-revision-1.json"
    result_new = project / LEAF
    staged = known.put(inputs / "explicit-synthetic-revision.txt", REVISION)
    revised = staged.resolve(strict=True)
    need(revised.samefile(staged) and revised.parent == inputs.resolve(strict=True), "CANONICAL_REVISED_INPUT")
    pin = known.sha(REVISION)
    files = {
        "baseline": b"def tally(n):\r\n    return n + 9\r\n",
        "proposal": known.canonical({"before":"n + 9","after":"n + 4"}) + b"\n",
        "policy": known.canonical({"schema":"DF-INTEGER-REVIEW/1","target":"tally","signature":["n"],
                                   "cases":[{"inputs":[3],"expected":7},{"inputs":[-4],"expected":0}]}) + b"\n",
    }
    mats = {}
    for role in known.ROLES:
        staged = known.put(inputs / ("synthetic-revision-eval-"+role+".txt"), files[role])
        final = staged.resolve(strict=True)
        need(final.samefile(staged) and final.parent == revised.parent, "CANONICAL_EVAL_INPUT")
        mats[role] = final
    pins = {r: known.sha(files[r]) for r in known.ROLES}
    common = ["--directory",str(project),"--project-id",identity,
              "--expected-original-binding-sha256",original_binding]
    args = ["local-verify-result","review-revise-and-keep-result",*common,
            "--revised-source",str(revised),"--revised-source-sha256",pin,*known.role_args(mats,pins,True)]

    if reopen_receipt:
        need(accept_result, "ONE_ACCEPTED_PATH")
        args.append("--include-reopen-bindings")
    before = known.capture(a.scratch)
    project_rel = project.relative_to(a.scratch).as_posix()
    revision_rel = revision_path.relative_to(a.scratch).as_posix()
    result_rel = result_new.relative_to(a.scratch).as_posix()

    def unchanged(base, observed, extra):
        return set(observed) == set(base) | extra and all(
            observed[k] == v for k,v in base.items() if k != project_rel)

    phase("ONE_EXPLICIT_REVISION_CONSENT")
    with known.Guided(launcher,caller,args) as flow:
        shown = flow.read()
        need(known.sha(known.canonical(shown)+b"\n") == DISPLAY and shown["review_sha256"] == REVIEW,
             "EXACT_DISPLAY")
        prompt = flow.read()
        first = prompt.get("challenge")
        need(type(first) is str and re.fullmatch(r"CONFIRM REVISION [0-9a-f]{64}",first) and
             prompt == dict(status="CONFIRM_SAME_SESSION_LOCAL_DRAFT_REVISION",project_id=identity,
                            scope=known.SCOPE,revised_source_sha256=pin,review_sha256=REVIEW,
                            reviewed_display_sha256=DISPLAY,challenge=first,timeout_seconds=60) and
             known.capture(a.scratch)==before and not os.path.lexists(revision_path)
             and not os.path.lexists(result_new), "NO_WRITE_BEFORE_REVISION_CONSENT")
        flow.send(first)
        ack = flow.read()
        revision_bytes = revision_path.read_bytes()
        revision_id = file_id(revision_path)
        revision_row = known.row(revision_bytes)
        need(ack == dict(status="LOCAL_DRAFT_REVISION_RETAINED",project_id=identity,scope=known.SCOPE,
                         draft_sha256=revision_row["wire_sha256"],revised_source_sha256=pin,
                         review_sha256=REVIEW,retained_original_preserved=True) and
             revision_row["review_sha256"] == REVIEW and revision_row["revised_source_sha256"] == pin,
             "EXACT_REVISION_ACK")
        phase("SECOND_RESULT_DECISION")
        verdict = flow.read()
        binding = verdict.get("binding_sha256")
        need(type(binding) is str and re.fullmatch(r"[0-9a-f]{64}",binding) and
             binding not in {"0"*64,original_binding}, "SEPARATE_REVISED_BINDING")
        expected = dict(status="LOCAL_CANDIDATE_MATCHED",schema="DF-LOCAL-OFFLINE-DRAFT-DATA-RESULT/1",
                        scope=known.SCOPE,origin="UNVERIFIED",binding_sha256=binding,
                        project_id=identity,current="REVISION",**dict.fromkeys(known.SAFETY,False),
                        comparison=dict(cases=[
                            dict(number=1,expected=7,baseline=dict(actual=12,status="mismatch"),
                                 candidate=dict(actual=7,status="matched")),
                            dict(number=2,expected=0,baseline=dict(actual=5,status="mismatch"),
                                 candidate=dict(actual=0,status="matched"))],
                            baseline_totals=dict(matched=0,mismatch=2),candidate_totals=dict(matched=2,mismatch=0)))
        need(verdict==expected, "EXACT_REVISED_VERDICT")
        keep_prompt = flow.read()
        second = keep_prompt.get("challenge")
        middle = known.capture(a.scratch)
        need(type(second) is str and re.fullmatch(r"[0-9a-f]{64}",second) and second != first.split()[-1] and
             keep_prompt == dict(status="CONFIRM_KEEP_LOCAL_REVIEWED_REVISION_RESULT",project_id=identity,challenge=second)
             and unchanged(before,middle,{revision_rel}) and not os.path.lexists(result_new),
             "SEPARATE_KEEP_PROMPT_NO_EFFECT")
        flow.send("CONFIRM KEEP "+second if accept_result else "DECLINE")
        outcome = flow.finish()
    after = known.capture(a.scratch)
    if accept_result:
        expected_ack = dict(status="LOCAL_REVIEWED_REVISION_RESULT_KEPT",project_id=identity)
        if reopen_receipt:
            expected_ack["reopen_bindings"] = dict(original_binding_sha256=original_binding,
                                                  review_sha256=ack["review_sha256"],
                                                  revised_binding_sha256=binding)
        need(outcome.returncode==0 and outcome.stderr==b"" and
             outcome.stdout==known.canonical(expected_ack)+b"\n", "FINAL_KEEP_ACK")
        grouped = known.row(outcome.stdout)["reopen_bindings"] if reopen_receipt else None
        raw = result_new.read_bytes()
        row = known.row(raw)
        roles = [[r,pins[r]] for r in known.ROLES]
        need(row["original_record_sha256"] == known.sha(original_result) and
             row["original_binding_sha256"] == original_binding and row["review_sha256"]==REVIEW and
             row["result"]==verdict and row["roles"]==roles and
             row["workspace"]["revision_envelope_sha256"]==known.sha(revision_bytes) and
             known.sha(known.canonical(dict(domain="DF-LOCAL-OFFLINE-DRAFT-DATA-BINDING/1",
                                            workspace=row["workspace"],verification_roles=roles)))==binding
             and unchanged(middle,after,{result_rel}), "EXACT_NEW_RESULT_SAME_REVISION")
        if reopen_receipt:
            open_command = ("open-reviewed-revision-result", "--directory", str(project),
                            "--project-id", identity,
                            "--expected-original-binding-sha256", grouped["original_binding_sha256"],
                            "--expected-review-sha256", grouped["review_sha256"],
                            "--expected-revised-binding-sha256", grouped["revised_binding_sha256"])
        else:
            open_command = ("open-reviewed-revision-result", *common, "--expected-review-sha256", REVIEW,
                            "--expected-revised-binding-sha256", binding)
        status = DUAL_STATUS
    else:
        need(outcome.returncode==2 and outcome.stdout==b"" and outcome.stderr.rstrip(b"\r\n")==
             b"LOCAL_REVISION_KEPT_RESULT_NOT_RETAINED" and before != after and after==middle and
             not os.path.lexists(result_new), "EXACT_DECLINE_RETAINS_ONLY_REVISION")
        open_command = ("open-revised-after-retained", *common)
        status = OPEN_STATUS

    need(old_id==(file_id(original),file_id(result_path)) and original.read_bytes()==old_draft and
         result_path.read_bytes()==original_result and file_id(revision_path)==revision_id and
         revision_path.read_bytes()==revision_bytes,"ORIGINALS_AND_COMMITTED_REVISION_UNCHANGED")

    phase("FRESH_REVISED_METADATA")
    for role,p in {"selected-revision":revised,**mats}.items():
        p.rename(moved/role)
        need(not os.path.lexists(p),"EXTERNAL_TEST_MATERIAL_ABSENT")
    read_before=known.capture(a.scratch)
    if private_probe is not None:
        need(reopen_receipt and accept_result and grouped is not None, "PRIVATE_SCOPE")
        private = private_probe(launcher, project, identity, grouped, known, phase)
        need(known.capture(a.scratch) == read_before
             and old_id == (file_id(original), file_id(result_path))
             and file_id(revision_path) == revision_id
             and known.checkout_unavailable(a.checkout_probe), "PRIVATE_READ_NO_WRITE")
        return dict(first_confirmations=1, second_confirmations=1, result_exit=outcome.returncode,
                    same_originals=True, **private)
    opened=known.launch(launcher,"local-verify-result",*open_command,cwd=caller)
    need(opened.returncode==0 and opened.stderr==b"" and opened.stdout==known.canonical(status)+b"\n" and
         known.capture(a.scratch)==read_before and known.checkout_unavailable(a.checkout_probe),"EXACT_FRESH_READ")
    if reopen_receipt:
        return dict(grouped_bindings_used=True, no_earlier_pin_fallback=True,
                    fresh_metadata_exact=True, same_originals=True,
                    first_confirmations=1, second_confirmations=1, result_exit=outcome.returncode)
    return dict(first_confirmations=1, second_confirmations=int(accept_result), exit=outcome.returncode,
                new_revision_count=1, new_revised_result_count=int(accept_result), originals_unchanged=True,
                distinct_prompts_no_early_write=True, metadata=status)


def worker(a, here, phase):
    from check_windows_installed_guided_keep_161 import worker as prerequisites
    import check_installed_local_confirmed_intent_preview_120 as known
    cases={}
    for accept, name in ((False,"declined"), (True,"accepted")):
        scratch=a.scratch / name
        known.private(scratch,a.sid)
        actual=SimpleNamespace(scratch=Path(scratch).resolve(strict=True),sid=a.sid,pin=a.pin,
                               checkout_probe=a.checkout_probe)
        cases[name]=prerequisites(actual,here,phase,candidate=BASE,
                                 after_keep=lambda **kw: after_keep(accept_result=accept,**kw))
    return dict(product_commit=BASE,package_sha256=a.pin,ordinary_sid=True,externally_verified=True,
                protected_checkout_denied=True,original_keep_confirmations=2,**cases)



def native_private_custody(launcher, project, identity, grouped, known, phase):
    """Use installed code and real guards; the version source and wire are synthetic."""
    from contextlib import contextmanager, redirect_stderr, redirect_stdout
    from importlib.util import module_from_spec, spec_from_file_location
    from io import StringIO
    import sys

    need = known.need
    phase("PRIVATE_INSTALLED_ORIGIN")
    target = launcher.resolve(strict=True).parents[1]
    spec = spec_from_file_location("df187_installed_launcher", launcher)
    installed = module_from_spec(spec)
    spec.loader.exec_module(installed)
    sys.path.insert(0, str(target))
    from distillflow import local_custody_seal, local_verify_result
    for module in (local_custody_seal, local_verify_result):
        need(Path(module.__file__).resolve(strict=True) == target / "distillflow" /
             (module.__name__.rsplit(".", 1)[-1] + ".py"), "ACTUAL_INSTALLED_ORIGIN")
    need(local_verify_result._isolated_windows_entry(), "INSTALLED_WINDOWS_ENTRY")

    def encode(value):
        return known.canonical(value) + b"\n"

    body = dict(status="LOCAL_PREVIEW_ONLY", current="REVISION", draft_status="UNSENT",
                intent=[dict(role="goal",text="Count synthetic lantern tags."),
                        dict(role="confirmed",text="Keep the north stack first."),
                        dict(role="confirmed",text="Keep the west stack last.")])
    reserve = dict(project_id=identity, current="REVISION", occurrence="6"*32,
                   binding=grouped["revised_binding_sha256"],
                   wire_profile="DF-W09-DUAL-UNSENT/1", expected_body_sha256=known.sha(encode(body)))
    req = encode(dict(jsonrpc="2.0",id=187,method="tools/call",
                      params=dict(name="local_confirmed_intent_preview",arguments={})))
    resp = encode(dict(jsonrpc="2.0",id=187,result={"isError":False,
                    "content":[dict(type="text",text=known.canonical(body).decode("utf-8"))]}))
    terminal = dict(occurrence=reserve["occurrence"], count=len(resp), drained_to_eof=True,
                    natural_exit=True, job_active_after_exit=0, sender_exit=0, responder_exit=0)
    status, raw = local_custody_seal.seal_observed_exchange(
        reserve=reserve, request=req, response=resp, observed_terminal=terminal)
    need(status == "LOCAL_SEALED_CLEAN" and type(raw) is bytes, "LOCAL_SYNTHETIC_SEAL")
    version, key = "synthetic-df187-version-only", "fixture/df187"
    pin = {k:v for k,v in reserve.items() if k != "expected_body_sha256"}
    pin.update(key=key, version=version, version_sha256=known.sha(version.encode("utf-8")),
               size=len(raw), sha256=known.sha(raw))

    def invoke(review, expect_calls):
        tracked = {"depth":0, "closed":0, "reads":0}

        @contextmanager
        def guard(*args, **kwargs):
            tracked["depth"] += 1
            try:
                with installed._first_directory(*args, **kwargs) as admitted:
                    yield admitted
                tracked["closed"] += 1
            finally:
                tracked["depth"] -= 1

        def fake_exact(actual_key, actual_version):
            tracked["reads"] += 1
            need(tracked == {"depth":0, "closed":2, "reads":1}
                 and (actual_key,actual_version) == (key,version), "EXACT_LOCAL_VERSION")
            return version, raw

        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = local_verify_result.verify_private_dual_custody_on_reopen(
                str(project), installed_root=target, guard=guard, project_id=identity,
                original_binding=grouped["original_binding_sha256"], review_sha256=review,
                revised_binding=grouped["revised_binding_sha256"], pin=pin, reserve=reserve,
                get_exact_version=fake_exact)
        need(tracked["depth"] == 0 and tracked["reads"] == expect_calls
             and not stdout.getvalue() and not stderr.getvalue(), "PRIVATE_NO_OUTPUT_OR_RETRY")
        return result, tracked["closed"]

    phase("PRIVATE_WRONG_REVIEW_ZERO_READ")
    good_review = grouped["review_sha256"]
    wrong_review = "0"*64 if good_review != "0"*64 else "1"*64
    need(invoke(wrong_review, 0)[0] == "UNKNOWN", "WRONG_REVIEW_NO_READ")
    phase("PRIVATE_EXACT_LOCAL_DUAL_READ")
    need(invoke(good_review, 1) == ("LOCAL_EXACT_VERSION_MATCH", 4), "NATIVE_DUAL_MATCH")
    return dict(actual_installed_native_guard=True, fake_exact_version_calls=1,
                four_completed_native_guard_closes=True, wrong_review_zero_read=True,
                private_no_output=True, no_provider=True)


def v15_installed_consumer(launcher, project, identity, grouped, known, phase, *, caller):
    """Use the installed subprocess's actual canonical preview; never send it to a model."""
    import base64
    import hashlib
    import json
    import v15_installed_preview_context as context

    phase("V15_WRONG_REVISED_BINDING")
    revised = grouped["revised_binding_sha256"]
    wrong = "0" * 64 if revised != "0" * 64 else "1" * 64
    common = ("local-verify-result", "open-reviewed-revision-result",
              "--directory", str(project), "--project-id", identity,
              "--expected-original-binding-sha256", grouped["original_binding_sha256"],
              "--expected-review-sha256", grouped["review_sha256"],
              "--expected-revised-binding-sha256")
    blocked = known.launch(launcher, *common, wrong, "--continuation-intent-preview", cwd=caller)
    known.need(blocked.returncode == 2 and not blocked.stdout and
               blocked.stderr.rstrip(b"\r\n") == b"LOCAL_VERIFY_RESULT_HOLD",
               "V15_WRONG_REVISED_BINDING")
    phase("V15_INSTALLED_PREVIEW")
    live = known.launch(launcher, *common, revised, "--continuation-intent-preview", cwd=caller)
    known.need(live.returncode == 0 and not live.stderr and 0 < len(live.stdout) <= 16384,
               "V15_INSTALLED_PREVIEW")
    row = json.loads(live.stdout, object_pairs_hook=context.unique_rows,
                     parse_constant=context.reject_constant)
    core = ("status", "current", "draft_status", "intent")
    pinned = dict(schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1", binding_sha256=revised,
                  origin="UNVERIFIED", local_verdict="LOCAL_CANDIDATE_MATCHED",
                  verification_scope="BOUNDED_LOCAL_INTEGER_CASES", task_completion="UNKNOWN")
    known.need(type(row) is dict and row.keys() == set(core) | set(pinned)
               and all(row[k] == v for k, v in pinned.items())
               and known.canonical(row) + b"\n" == live.stdout, "V15_EXACT_WRAPPER")
    projected = known.canonical({k: row[k] for k in core}) + b"\n"
    phase("V15_CONSUMER")
    private_project_pin = hashlib.sha256(b"DF-V15-SYNTHETIC-PROJECT/1:" +
                                        identity.encode("ascii")).hexdigest()
    # The installed CLI checks the project selector. It does not emit project identity
    # in this output, so the observation's project provenance is this guarded invocation.
    expected_hash = "1960d3c101838859f845ba59ecce2bece29da94ac7ff3a169789e729f8f64834"
    selected = context.Selection(private_project_pin, revised, expected_hash, context.INSTALLED)
    observed = context.Selection(private_project_pin, row["binding_sha256"],
                                  hashlib.sha256(projected).hexdigest(), context.INSTALLED)
    prepared = context.prepare(selected=selected, observed=observed, raw=projected)
    known.need(prepared.project_context_utf8 == projected and prepared.prefix_utf8 == context.FIXED_PREFIX,
               "V15_EXACT_CONSUMED_CONTEXT")
    known.need(len(prepared.project_context_utf8) == 257, "V15_PUBLIC_BOUND")
    return dict(public_fixture_b64=base64.b64encode(prepared.project_context_utf8).decode("ascii"),
                installed_v1_preview=True, consumed_actual_preview_once=True,
                wrong_binding_zero_output=True, private_no_output=True,
                no_provider=True, no_native_dot=True)


def worker187(a, here, phase):
    from check_windows_installed_guided_keep_161 import worker as prerequisites
    outcome = prerequisites(a, here, phase, candidate=CUSTODY187_SOURCE,
                            after_keep=lambda **kw: after_keep(accept_result=True, reopen_receipt=True,
                                                                private_probe=lambda *args: v15_installed_consumer(*args, caller=kw["caller"]), **kw))
    return dict(product_commit=CUSTODY187_SOURCE, package_sha256=a.pin, ordinary_sid=True,
                externally_verified=True, protected_checkout_denied=True, original_keep_confirmations=1,
                **outcome)
