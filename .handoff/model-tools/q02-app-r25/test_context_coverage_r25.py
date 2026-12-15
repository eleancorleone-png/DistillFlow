"""Windows: actual isolated native fragment -> W06 CAS -> Meter -> reconciliation."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parent), sys.argv[1]]

from context_coverage_r25 import attach_metered, pin_coverage, reconcile_coverage, HOLD, MATCH
from context_reconcile_r24 import reconcile_attachment
from distillflow.lifecycle import Lifecycle
from distillflow.meter import Meter
from distillflow.state import FixtureAuthority, Session, State, StateError
from held_acl_r20 import sample_held_windows_object
from personal_read_r19 import NativeRead, Plan, digest
from selected_native_context_r22 import Selection, fixture_project_scope, observe_selected, PROFILE


def must(ok, reason):
    if not ok:
        raise AssertionError(reason)


def main():
    passed = []
    with TemporaryDirectory(prefix="q25-") as tmp:
        root = Path(tmp)
        raw = bytes(range(256)) * 16
        target = root / "ordinary.txt"
        target.write_bytes(raw)
        authority = FixtureAuthority()
        session = Session("reader", "workspace")
        other = Session("other", "workspace")
        for actor in (session, other):
            authority.set_grant(actor, read=True, write=True)
        path = root / "state.sqlite"
        db = State(path, authority, create=True)
        try:
            db.create_project(session)
            Lifecycle(db).configure(session, global_limit=20, account_limits={"fixture":20,"other":20},
                   project_limits={"workspace":20}, task_limit=20, attempt_limit=10,
                   verification_reserve=1, max_active=1, max_attempts=1, max_seconds=10)

            def fresh(nonce):
                h = NativeRead(target)
                sample = sample_held_windows_object(h.h)
                plan = Plan(nonce * 32, sample.object_id, 3072, 8192, 9728,
                            monotonic_ns() + 9_000_000_000)
                sel = Selection(fixture_project_scope(session), plan, sample)
                return h, dict(workspace=root, selected=sel, pin=pin_coverage(db, session, sel, "fixture"))

            def run(nonce, expected):
                h, args = fresh(nonce)
                result = attach_metered(db, session, **args, owned_source=h)
                must(result["status"] == expected and not h.h and h.spent, nonce)
                return dict(**args, expected_returned=1024, expected_digest=digest(raw[3072:]))

            bad, opts = fresh("e")
            badpin = replace(opts["pin"], meter_rev=float(opts["pin"].meter_rev))
            reply = attach_metered(db, session, owned_source=bad, **(opts | {"pin":badpin}))
            must(reply["status"] == HOLD and not bad.h and not bad.spent and
                 not (root / opts["selected"].plan.nonce).exists(), "pin types")
            passed.append("noncanonical_pin_rejected_before_read")
            stale, opts = fresh("f")
            Meter(Lifecycle(db)).observe(session, source="q02-personal-fixture-r20",
                    account="fixture", statement=PROFILE, event_id=opts["selected"].plan.nonce,
                    kind="logical_local_read", body={"before":True})
            reply = attach_metered(db, session, owned_source=stale, **opts)
            must(reply["status"] == HOLD and not stale.h and not stale.spent, "prior observation")
            passed.append("existing_observation_rejects_transfer")
            good = run("a", MATCH)
            must(len(Lifecycle(db)._load()["observations"]) == 2, "meter row")
            passed.append("real_selected_short_read_cas_observation")
            with patch.object(Meter, "observe", side_effect=OSError("before_observe")):
                gap = run("b", HOLD)
            must(reconcile_attachment(db, session, **(gap | {"pin":gap["pin"].attachment}))
                 ["status"] == "MATCHED_HISTORICAL_ATTACHMENT_FIXTURE_ONLY", "committed CAS")
            passed.append("cas_survives_observation_interruption")
            try:
                pin_coverage(db, session, gap["selected"], "fixture")
            except ValueError:
                passed.append("cas_without_meter_prevents_new_pin")
            else:
                raise AssertionError("existing attachment")
            original = Meter.observe

            def lose_reply(*args, **kw):
                must(original(*args, **kw) == "recorded_not_settlement", "observation")
                raise OSError("lost_after_meter")

            with patch.object(Meter, "observe", lose_reply):
                lost = run("c", HOLD)
            ambiguous = run("d", MATCH)
            must(observe_selected(Meter(Lifecycle(db)), session, account="other",
                 **{k:v for k,v in ambiguous.items() if k != "pin"})["status"]
                 == "recorded_not_settlement", "second account")
            db.close()
            target.unlink()
            db = State(path, authority)

            def check(label, args, expected=HOLD, actor=session):
                changes = db._db.total_changes
                with patch.object(db, "submit", side_effect=AssertionError("submit")), \
                     patch.object(NativeRead, "one_read", side_effect=AssertionError("read")), \
                     patch.object(Meter, "observe", side_effect=AssertionError("observation")):
                    reply = reconcile_coverage(db, actor, **args)
                must(reply["status"] == expected and reply["coverage_elsewhere"] == "UNKNOWN"
                     and all(reply[x] is False for x in
                     ("accepted","retry","independent","authorized","settlement"))
                     and changes == db._db.total_changes, label)
                passed.append(label)

            check("exact_observation_after_lost_reply_and_reopen", lost, MATCH)
            check("later_unrelated_append", good, MATCH)
            check("missing_observation", gap)
            check("second_account_ambiguous", ambiguous)
            check("changed_digest", good | {"expected_digest":"0"*64})
            check("other_principal", good, actor=other)
            check("different_account", good | {"pin":replace(good["pin"],account="other")})
            check("different_preimage", good | {"pin":replace(good["pin"],meter_sha256="f"*64)})
            db._db.execute("UPDATE w04_journal SET event='other' WHERE seq=?",
                            (lost["pin"].meter_rev + 1,))
            check("original_journal_mismatch", lost)
            check("unaffected_earlier_entry", good, MATCH)
            with patch.object(authority, "require", side_effect=StateError("denied")):
                check("read_denied_before_lookup", good)
            result = Meter(Lifecycle(db)).observe(session, source="q02-personal-fixture-r20",
                     account="fixture", statement=PROFILE, event_id=good["selected"].plan.nonce,
                     kind="logical_local_read", body={"different":True})
            must(result == "conflict", "W06 conflict")
            check("meter_conflict", good)
            authority.set_grant(session, read=False, write=False)
            check("revoked", good)
        finally:
            db.close()
    print(json.dumps(dict(status="PASS", fixture="SYNTHETIC", passed=passed,
                          production=False, accepted=False, old_q02_accepted=False)))


if __name__ == "__main__":
    main()
