"""One ordinary hosted installed dual local preview, without a host or model."""
from check_windows_installed_two_decision_revision_result_171 import after_keep, REVIEW, file_id
from check_windows_installed_guided_keep_161 import worker as seed

BASE = "1fad667d04c37c18898d849a3f14e9a310440db6"
EXPECTED_INTENT = [dict(role="goal",text="Count synthetic lantern tags."),
                   dict(role="confirmed",text="Keep the north stack first."),
                   dict(role="confirmed",text="Keep the west stack last.")]


def prove(*, a, known, phase, launcher, project, common, binding, original_mat, revision_record,
          original_draft, result_new, seal_snapshot):
    need=known.need
    phase("FRESH_NATIVE_DUAL_PREVIEW")
    objects=(original_draft,original_mat,revision_record,result_new)
    observed=[file_id(p) for p in objects]
    need(known.capture(project)==seal_snapshot,"PROJECT_READY_UNCHANGED")
    owned_before=known.capture(a.scratch)
    context=["local-verify-result","open-reviewed-revision-result",*common,
             "--expected-review-sha256",REVIEW,"--expected-revised-binding-sha256"]
    cwd=project.parent
    expected=dict(schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1",status="LOCAL_PREVIEW_ONLY",
                  current="REVISION",binding_sha256=binding,draft_status="UNSENT",
                  local_verdict="LOCAL_CANDIDATE_MATCHED",origin="UNVERIFIED",
                  verification_scope="BOUNDED_LOCAL_INTEGER_CASES",task_completion="UNKNOWN",
                  intent=EXPECTED_INTENT)
    receipt=known.launch(launcher,*context,binding,"--continuation-intent-preview",cwd=cwd)
    need(receipt.returncode==0 and receipt.stderr==b"" and receipt.stdout==known.canonical(expected)+b"\n"
         and known.capture(project)==seal_snapshot and known.capture(a.scratch)==owned_before
         and [file_id(p) for p in objects]==observed,
         "EXACT_CURRENT_PROJECTION_AND_NO_WRITE")
    phase("WRONG_DUAL_PIN")
    wrong="0"*64 if binding!="0"*64 else "1"*64
    bad=known.launch(launcher,*context,wrong,"--continuation-intent-preview",cwd=cwd)
    known.keep_hold(bad)
    need(known.capture(project)==seal_snapshot and known.capture(a.scratch)==owned_before
         and [file_id(p) for p in objects]==observed
         and known.checkout_unavailable(a.checkout_probe),"WRONG_PIN_NO_BODY_OR_WRITE")
    return dict(product_commit=BASE,package_sha256=a.pin,ordinary_sid=True,externally_verified=True,
                protected_checkout_denied=True,fresh_actual_cli=True,wrong_exit=2,wrong_empty_stdout=True,
                revised_confirmed_only=True,objects_unchanged=True,local_read_only=True,
                original_keep_confirmations=1,editor_invoked=False,model_invoked=False)


def worker(a, here, phase):
    return seed(a,here,phase,candidate=BASE,
                after_keep=lambda **kw: after_keep(accept_result=True,on_dual=prove,**kw))

