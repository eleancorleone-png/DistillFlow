"""Original Windows, local synthetic fixtures. No roles or production evidence."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parent), sys.argv[1]]

from context_coverage_r25 import attach_metered, pin_coverage, MATCH
from distillflow.lifecycle import Lifecycle
from distillflow.meter import Meter
from distillflow.state import FixtureAuthority, Session, State, StateError
from held_acl_r20 import sample_held_windows_object
from personal_read_r19 import NativeRead, Plan, digest
from selected_native_context_r22 import Selection, fixture_project_scope
from selected_index_r26 import Entry, Version, catalog_sha256, find_selected, FOUND, HOLD


def must(ok, reason):
    if not ok:
        raise AssertionError(reason)


def main():
    passed = []
    with TemporaryDirectory(prefix="q26-") as tmp:
        root = Path(tmp)
        auth = FixtureAuthority()
        actor, other = Session("reader", "workspace"), Session("other", "workspace")
        for s in (actor, other):
            auth.set_grant(s, read=True, write=True, backup=True)
        path = root / "state.sqlite"
        db = State(path, auth, create=True)
        try:
            db.create_project(actor)
            Lifecycle(db).configure(actor, global_limit=20, account_limits={"fixture":20},
                   project_limits={"workspace":20}, task_limit=20, attempt_limit=10,
                   verification_reserve=1, max_active=1, max_attempts=1, max_seconds=10)

            def attach(nonce, data, offset=0):
                src = root / (nonce + ".py")
                src.write_bytes(data)
                h = NativeRead(src)
                sample = sample_held_windows_object(h.h)
                p = Plan(nonce * 32, sample.object_id, offset, 8192, 9728,
                         monotonic_ns() + 9_000_000_000)
                sel = Selection(fixture_project_scope(actor), p, sample)
                pin = pin_coverage(db, actor, sel, "fixture")
                out = attach_metered(db, actor, workspace=root, selected=sel, pin=pin,
                                     owned_source=h)
                must(out["status"] == MATCH and not h.h and h.spent, "R25 attachment " + nonce)
                src.unlink()  # no later source read possible
                return Version(sel, pin, len(data[offset:]), digest(data[offset:]))

            def expect(entries):
                seq = db._water()
                return dict(entries=entries, write_seq=seq,
                            expected_catalog_sha256=catalog_sha256(entries, seq))

            old = b"import helper\n\ndef target():\n    return 1\n"
            new = old.replace(b"return 1", b"return 26")
            v1 = attach("a", old)
            old_catalog = expect((Entry("pkg/main.py", v1),))
            v2 = attach("b", new)
            other_file = attach("c", b"from . import local\nclass C:\n    def target(self): pass\nraise RuntimeError()\n")
            invalid = attach("d", b"\xffnot utf8")
            offset = attach("e", b"#nottop\nclass Partial: pass\n", 8)
            current = Entry("pkg/main.py", v2, v1)
            extra = Entry("pkg/helper.py", other_file)
            bad = Entry("pkg/opaque.py", invalid)
            args = expect((current, extra, bad))
            db.close()
            db = State(path, auth)
            changes = db._db.total_changes

            def query(opts=args, who=actor, status=FOUND, **filters):
                with patch.object(db, "submit", side_effect=AssertionError("submit")), \
                     patch.object(NativeRead, "one_read", side_effect=AssertionError("read")), \
                     patch.object(Meter, "observe", side_effect=AssertionError("meter")):
                    r = find_selected(db, who, workspace=root, **opts, **filters)
                must(r["status"] == status and r["coverage_elsewhere"] == "UNKNOWN" and
                     r["source_file_complete"] == "UNKNOWN" and not r["retry"] and
                     not r["accepted"] and not r["independent"] and
                     db._db.total_changes == changes, (status, r["status"]))
                if status == HOLD:
                    must(not r["rows"] and not r["unparsed"], "no partial metadata")
                return r

            found = query(symbol="target", imported="helper")
            item, = found["rows"]
            must(item["label"] == current.label and item["current"]["sha256"] == digest(new)
                 and item["previous"]["sha256"] == digest(old)
                 and item["declarations"]["symbols"] == [("target", 3, 4)]
                 and item["declarations"]["imports"] == [("helper", 1)]
                 and found["unparsed"] == [bad.label], "index")
            passed.append("r25_cas_meter_to_w06_selected_symbols_and_static_import")
            pos = old.index(b"1")
            must(item["change"] == dict(changed=True, previous=(pos, pos+1),
                                         current=(pos, pos+2)), "diff")
            passed.append("retained_byte_diff_after_reopen_without_source")
            with patch.object(db, "read_artifact", wraps=db.read_artifact) as blob:
                one, = query(label=extra.label)["rows"]
                must(blob.call_count == 1 and not one["change"] and
                     one["declarations"]["imports"] == [(".", 1)], "one selector")
            passed.append("named_lookup_only_selected_object_no_import_execution")
            must(not query(label="unknown.py")["rows"] and
                 query(label=bad.label, symbol="target")["unparsed"] == [bad.label], "unknown")
            passed.append("unparsed_and_unselected_stay_unknown")
            query(old_catalog, status=HOLD)
            query(who=other, status=HOLD)
            query(args | {"entries":(replace(current, label="other.py"), extra, bad)}, status=HOLD)
            query(expect((replace(current, current=replace(v2, sha256="0"*64)),)), status=HOLD)
            passed.append("stale_watermark_actor_relabel_and_digest_rejected")
            for entries in [(Entry("x.py", v1, v2),), (Entry("x.py", offset),),
                            (current, replace(extra, label="pkg/Main.py")),
                            (current, Entry("alias.py", v2)), (replace(current, label="../x.py"),)]:
                try:
                    expect(entries)
                except ValueError:
                    continue
                raise AssertionError("bad catalog")
            passed.append("order_offset_case_alias_nonce_path_rejected")
            try:
                db.backup_project(actor)
            except StateError as exc:
                must(str(exc) == "w04_backup_requires_qualified_continuity", "backup reason")
                passed.append("w06_configured_meter_backup_still_fenced")
            else:
                raise AssertionError("backup accepted")
            authority_stamp = auth.acl_revision
            must(auth.permits(actor, "read") and authority_stamp == v2.pin.attachment.acl_revision,
                 "pre-revoke")
            db._db.execute("UPDATE artifact SET bytes=? WHERE project=? AND id=?",
                            (b"x"*invalid.returned, actor.project_id, "q02-fragment-" + "d"*32))
            changes = db._db.total_changes
            query(status=HOLD)
            must(len(query(label=current.label)["rows"]) == 1, "no unrelated scan")
            passed.append("bad_selected_blob_no_partial_result_unselected_not_certified")
            auth.set_grant(actor, read=False)
            query(label=current.label, status=HOLD)
            passed.append("revoked_no_result")
        finally:
            db.close()
    print(json.dumps(dict(status="PASS", fixture="SYNTHETIC", passed=passed,
                          production=False, accepted=False, old_q02_accepted=False)))


if __name__ == "__main__":
    main()
