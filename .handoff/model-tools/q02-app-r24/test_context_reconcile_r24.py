"""Original Windows isolated replay. Uses W06's own before/after-commit fault hook."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parent), sys.argv[1]]
from context_reconcile_r24 import pin_attachment, reconcile_attachment
from context_state_r23 import attach_selected_context
from distillflow.state import FixtureAuthority, Session, State
from held_acl_r20 import sample_held_windows_object
from personal_read_r19 import NativeRead, Plan, digest
from selected_native_context_r22 import Selection, fixture_project_scope

MATCH = "MATCHED_HISTORICAL_ATTACHMENT_FIXTURE_ONLY"
HOLD = "HOLD_ATTACHMENT_UNKNOWN"


def must(ok, label):
    if not ok:
        raise AssertionError(label)


def main():
    passed = []
    with TemporaryDirectory(prefix="r24-q02-") as tmp:
        root = Path(tmp)
        raw = bytes(range(256)) * 16
        target = root / "ordinary.txt"
        target.write_bytes(raw)
        authority = FixtureAuthority()
        session = Session("reader", "workspace")
        other = Session("reader2", "workspace")
        for actor in (session, other):
            authority.set_grant(actor, read=True, write=True)
        path = root / "state.sqlite"
        db = State(path, authority, create=True)
        try:
            db.create_project(session)

            def attempt(nonce, cut):
                handle = NativeRead(target)
                sample = sample_held_windows_object(handle.h)
                plan = Plan(nonce * 32, sample.object_id, 3072, 8192, 9728,
                            monotonic_ns() + 9_000_000_000)
                selected = Selection(fixture_project_scope(session), plan, sample)
                pin = pin_attachment(db, session, selected)
                seen = []
                submit = db.submit

                def fault(stage):
                    seen.append(stage)
                    if stage == cut:
                        raise OSError("isolated reply unavailable")

                with patch.object(db, "submit", side_effect=lambda s, c: submit(s, c, fault=fault)):
                    ret = attach_selected_context(db, session, workspace=root,
                                                  selected=selected, owned_source=handle)
                must(seen[-1] == cut and ret["status"] == "HOLD_CONTEXT_OR_COMMIT_UNKNOWN"
                     and not handle.h and handle.spent, "actual W06 cut")
                return dict(workspace=root, selected=selected, pin=pin,
                            expected_returned=len(raw[3072:]), expected_digest=digest(raw[3072:]))

            rolled = attempt("a", "before_commit")
            committed = attempt("b", "after_commit")
            control = attempt("c", "after_commit")
            db.close()
            target.unlink()  # lost original is not reread
            db = State(path, authority)
            changes = db._db.total_changes

            def check(label, expectation, inputs, actor=session):
                with patch.object(db, "submit", side_effect=AssertionError("redispatch")), \
                        patch.object(NativeRead, "one_read", side_effect=AssertionError("reread")):
                    reply = reconcile_attachment(db, actor, **inputs)
                must(reply["status"] == expectation and reply["coverage_elsewhere"] == "UNKNOWN"
                     and all(reply[k] is False for k in ("accepted", "retry", "authorized",
                     "dispatched", "read_selected_source")), label)
                passed.append(label)

            check("missing_commit_stays_unknown", HOLD, rolled)
            check("lost_reply_exact_commit_after_reopen", MATCH, committed)
            check("wrong_principal", HOLD, committed, other)
            pin = committed["pin"]
            check("wrong_expected_count", HOLD, dict(committed, expected_returned=1023))
            check("wrong_target", HOLD, dict(committed, expected_digest="1"*64))
            check("wrong_pre_revision", HOLD, dict(committed, pin=replace(pin, pre_revision=1)))
            check("wrong_generation", HOLD, dict(committed, pin=replace(pin, generation=2)))
            db._db.execute("BEGIN")
            try:
                check("open_transaction_rejected", HOLD, committed)
            finally:
                db._db.execute("ROLLBACK")
            must(db._db.total_changes == changes and db.revision(session) == 2, "read-only")
            # Mutate only this disposable test DB. Never repair mismatched evidence.
            db._db.execute("UPDATE command SET request_hash=? WHERE id=?",
                           ("0"*64, "q02-fragment-" + committed["selected"].plan.nonce))
            check("wrong_request_hash", HOLD, committed)
            check("untouched_positive_before_revocation", MATCH, control)
            authority.set_grant(session, read=False, write=False)
            check("revoked", HOLD, control)
        finally:
            db.close()
    print(json.dumps(dict(fixture_only=True, runtime="WINDOWS", passed=passed,
                          read_selected_source_during_recovery=False, production=False,
                          old_q02_accepted=False, accepted=False), sort_keys=True))


if __name__ == "__main__":
    main()
