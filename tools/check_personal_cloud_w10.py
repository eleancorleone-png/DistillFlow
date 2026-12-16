"""CI-only witness for an actually installed W10 L0 fixture reuse path.

The existing installation harness verifies package bytes and the Windows
ordinary-user token; this checker verifies exact import locations and Linux
non-root. The checker is the fixture operator, not part of W10 authorization.
"""
from dataclasses import asdict, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch


BODY = b"Goal: run\nRequirement: Do not save backups"
HISTORICAL_COMMIT = "963685eecf5599109d6c8837c550fdc153bff5fc"
HISTORICAL_PATH = "tests/test_W06.py::IntentTests.test_clarification_and_literal_near_misses"
KEY = "fixture-w06-literal-boundary"
RESOURCE = "fixtures/w06-literal.txt"
PROJECT = "fixture-w10"
FCLASS = "synthetic_local_only"
TASK = "fixture-l0"


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def dig(data):
    return sha256(data).hexdigest()


def main(installed):
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "ISOLATED_PYTHON_REQUIRED")
    need(os.name == "nt" or (sys.platform.startswith("linux") and os.geteuid() != 0),
         "WINDOWS_OR_NONROOT_LINUX_REQUIRED")
    installed = installed.resolve(strict=True)
    need(installed.is_dir(), "VERIFIED_INSTALL_DIRECTORY_REQUIRED")
    sys.path.insert(0, str(installed))
    from distillflow import control, execution, intent, research, state

    for mod in (control, execution, intent, research, state):
        want = installed / "distillflow" / (mod.__name__.rsplit(".", 1)[1] + ".py")
        need(Path(mod.__file__).resolve(strict=True) == want, "INSTALLED_IMPORT_NOT_BOUND")

    pin = research.PIN
    pinned = {"history_commit": HISTORICAL_COMMIT, "history_path": HISTORICAL_PATH,
              "project_id": PROJECT, "resource": RESOURCE, "version": 1,
              "classification": FCLASS, "content_sha256": dig(BODY), "byte_count": len(BODY)}
    need(research.LOCAL_MEMORY_KEY == KEY and all(getattr(pin, k) == v for k, v in pinned.items()),
         "HISTORICAL_FIXTURE_PIN_DIFFERENT")
    pin_object = asdict(pin)
    need(pin_object.get("scope") == TASK,
         "PIN_SCOPE_MISSING")

    def setup():
        authority = state.FixtureAuthority()
        session = state.Session("fixture-operator", PROJECT)
        authority.set_grant(session, read=True, write=True)
        broker = execution.SyntheticBroker(authority)
        broker.policy.set_task(session, TASK, 1)
        write = control.Operation(session, TASK, 1, "write", RESOURCE, 0, FCLASS,
                                  payload=BODY, expected_digest=dig(b""))
        broker.perform(write, broker.policy.approve(write, owner_scope_ref="fixture-w10-seeding"))
        read = control.Operation(session, TASK, 1, "read", RESOURCE, 1, FCLASS,
                                 expected_digest=dig(BODY))
        return authority, broker, read

    def joint(fixture, ticket, *, op=None, key=KEY, expected_pin=pin):
        return research.review_local_asset(key, broker=fixture[1], operation=op or fixture[2],
                                           ticket=ticket, expected_pin=expected_pin)

    def token(fixture, *, op=None, ttl=30):
        return fixture[1].policy.approve(op or fixture[2], owner_scope_ref="fixture-w10-review",
                                         ttl_seconds=ttl)

    def no_candidate(out):
        need(out["status"] == "HOLD" and out.get("candidate") is None
             and out.get("output_sha256") is None and out["formal_acceptance"] is False,
             "HOLD_EMITTED_CANDIDATE")

    def actual_read(f, out, before):
        effects = f[1].fixture_effects()
        need(len(effects) == before + 1, "READ_COUNT_NOT_ONE")
        op, effect = f[2], effects[-1]
        need(effect["action"] == "read" and effect["operation_digest"] == op.binding()
             and effect["content_digest"] == dig(BODY) and effect["before_digest"] == dig(BODY)
             and effect["before_revision"] == effect["after_revision"] == 1
             and effect["before_size"] == effect["after_size"] == len(BODY)
             and effect["classification"] == FCLASS and effect["external_effect"] is False,
             "EFFECT_NOT_EXACT_FIXTURE_READ")
        matches = [d for d in f[0].fixture_audit() if d["sequence"] == out["read_receipt_ref"]]
        need(len(matches) == 1, "READ_RECEIPT_NOT_RETAINED")
        receipt = matches[0]
        need(receipt["outcome"] == "allowed_synthetic" and receipt["action"] == "read"
             and receipt["project"] == PROJECT and receipt["principal"] == op.session.principal_id
             and receipt["operation_digest"] == op.binding()
             and receipt["content_digest"] == dig(BODY)
             and receipt["approval_ref"] == effect["approval_ref"]
             and out["operation_sha256"] == op.binding()
             and out["content_sha256"] == dig(BODY), "RECEIPT_OR_OUTPUT_BINDING_WRONG")
        approvals = [d for d in f[0].fixture_audit() if d["sequence"] == receipt["approval_ref"]]
        need(len(approvals) == 1 and approvals[0]["outcome"] == "approved_fixture"
             and approvals[0]["action"] == "read" and approvals[0]["operation_digest"] == op.binding(),
             "READ_RECEIPT_NOT_BOUND_TO_SEPARATE_APPROVAL")
        return receipt

    def positive(f, tok):
        before = len(f[1].fixture_effects())
        out = joint(f, tok)
        need(out["status"] == "LOCAL_ASSET_REUSED" and out["phase"] == "rendered"
             and out["read_observation"] == "RECORDED" and out["formal_acceptance"] is False,
             "HISTORICAL_ASSET_REUSE_FAILED")
        actual_read(f, out, before)
        need(type(out["candidate"]) is str, "JSON_STRING_EXPECTED")
        candidate = out["candidate"].encode("utf-8")
        legacy = intent.render_intent(intent.Source.capture(TASK, BODY), representation="json",
                                      limit=8192, allow_raw_fallback=False)
        need(legacy.mode == "json" and candidate == legacy.payload
             and out["output_sha256"] == dig(candidate), "RENDER_MISMATCH")
        message = json.loads(candidate)
        requirement = b"Do not save backups"
        start = BODY.index(requirement)
        need(message["source_sha256"] == dig(BODY) and message["task_id"] == TASK
             and message["records"] == [
                 {"role":"goal","text":"run","ranges":[[6, 9]]},
                 {"role":"confirmed","text":requirement.decode(),"ranges":[[start, len(BODY)]]}]
             and not message["ambiguities"], "RENDER_LITERAL_OR_RANGES_LOST")
        need(all(out.get("source", {}).get(k) == v for k, v in pinned.items()),
             "SOURCE_PIN_METADATA_MISSING")
        return out

    def ingress(f, tok, **change):
        before = (len(f[1].fixture_effects()), len(f[0].fixture_audit()))
        out = joint(f, tok, **change)
        no_candidate(out)
        need(out["phase"] == "ingress" and out["read_observation"] == "NO_READ_REQUESTED"
             and out.get("read_receipt_ref") is None
             and before == (len(f[1].fixture_effects()), len(f[0].fixture_audit())),
             "INGRESS_REJECTION_CALLED_BROKER")
        return out["phase"]

    def broker_reject(f, tok):
        fx0 = len(f[1].fixture_effects())
        a0 = len(f[0].fixture_audit())
        out = joint(f, tok)
        no_candidate(out)
        audit = f[0].fixture_audit()[a0:]
        need(out["phase"] == "broker" and out["read_observation"] == "NO_ACCEPTED_READ"
             and out.get("read_receipt_ref") is None and len(f[1].fixture_effects()) == fx0
             and len(audit) == 1 and audit[0]["action"] == "read" and audit[0]["outcome"] == "denied"
             and audit[0]["operation_digest"] == f[2].binding(), "BROKER_DENIAL_LOST_OR_CHANGED")
        return audit[0]["reason"]

    baseline = setup()
    slot = token(baseline)
    cases = {}
    cases["unknown_key"] = ingress(baseline, slot, key="fixture-unknown")
    bad_adapter = research.review_local_asset(KEY, broker=object(), operation=baseline[2],
                                              ticket=slot, expected_pin=pin)
    no_candidate(bad_adapter)
    need(bad_adapter["phase"] == "ingress" and bad_adapter["read_observation"] == "NO_READ_REQUESTED",
         "UNSUPPORTED_BROKER_ACCEPTED")
    cases["unsupported_adapter"] = bad_adapter["phase"]
    cases["wrong_pin"] = ingress(baseline, slot, expected_pin=replace(pin, content_sha256="0"*64))
    cases["wrong_project"] = ingress(baseline, slot, op=replace(
        baseline[2], session=state.Session("fixture-operator", "fixture-other")))
    cases["wrong_revision"] = ingress(baseline, slot, op=replace(baseline[2], expected_revision=2))
    cases["wrong_class"] = ingress(baseline, slot, op=replace(
        baseline[2], classification="synthetic_exportable"))
    cases["wrong_resource"] = ingress(baseline, slot, op=replace(
        baseline[2], resource="fixtures/w06-other.txt"))
    nonread = replace(baseline[2], action="write", payload=b"other synthetic bytes")
    cases["separately_approved_non_read"] = ingress(baseline, token(baseline, op=nonread), op=nonread)
    good = positive(baseline, slot)
    cases["reused_ticket"] = broker_reject(baseline, slot)
    need(cases["reused_ticket"] == "ticket_mismatch_or_consumed", "TICKET_NOT_SINGLE_USE")
    independent = setup()
    good2 = positive(independent, token(independent))
    need(good2["output_sha256"] == good["output_sha256"]
         and good2["candidate"] == good["candidate"], "DETERMINISM_WITH_NEW_AUTHORIZATION_FAILED")

    revoked = setup()
    old = token(revoked)
    revoked[0].set_grant(revoked[2].session, read=False)
    cases["revoked_ticket"] = broker_reject(revoked, old)
    need(cases["revoked_ticket"] == "acl_denied", "EXPECTED_CURRENT_ACL_DENIAL")

    expired = setup()
    with patch.object(control, "monotonic", return_value=10.0):
        old = token(expired, ttl=1)
    with patch.object(control, "monotonic", return_value=11.0):
        cases["expired_ticket"] = broker_reject(expired, old)
    need(cases["expired_ticket"] == "stale_or_expired_ticket", "EXPIRY_BOUNDARY_NOT_ENFORCED")

    blocked = setup()
    no_render = intent.Rendering("blocked", b"", "synthetic_checker_fault", dig(BODY))
    with patch.object(research, "render_intent", return_value=no_render) as render:
        out = joint(blocked, token(blocked))
    no_candidate(out)
    need(render.call_count == 1 and out["phase"] == "render" and out["read_observation"] == "RECORDED",
         "RENDER_FAULT_MISREPRESENTED_READ")
    actual_read(blocked, out, 1)
    cases["postread_render_block"] = out["phase"]

    late_revoke = setup()
    real_render = intent.render_intent

    def revoke_during_render(source, **options):
        rendered = real_render(source, **options)
        late_revoke[0].set_grant(late_revoke[2].session, read=False)
        return rendered

    with patch.object(research, "render_intent", side_effect=revoke_during_render):
        hold = joint(late_revoke, token(late_revoke))
    no_candidate(hold)
    need(hold["phase"] == "render" and hold["read_observation"] == "RECORDED",
         "REVOKED_DURING_RENDER_COULD_RETRIEVE_CANDIDATE")
    actual_read(late_revoke, hold, 1)
    cases["revoke_during_render"] = hold["phase"]

    print(json.dumps({"status": "INSTALLED_W10_LOCAL_ASSET_REUSE_PASS",
                      "historical_commit": HISTORICAL_COMMIT, "historical_path": HISTORICAL_PATH,
                      "fixture_source_sha256": dig(BODY), "render_sha256": good["output_sha256"],
                      "operation_sha256": good["operation_sha256"],
                      "positive_independent_authorizations": 2, "cases": cases,
                      "linux_nonroot": os.geteuid() != 0 if os.name != "nt" else None,
                      "ordinary_windows_token_proof": "OUTER_INSTALL_HARNESS" if os.name == "nt" else None,
                      "formal_acceptance": False, "network_telemetry": "NOT_MEASURED"}, sort_keys=True))


if __name__ == "__main__":
    _, folder = sys.argv
    main(Path(folder))
