"""Windows SDK integration. All source files are disposable, explicitly approved here."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import FilePersonal, FileMode, PersonalContext
from distillflow.contracts import Command
from distillflow.state import FixtureAuthority, Session, State, StateError, canonical, digest


@unittest.skipUnless(os.name == "nt", "real Windows FILE Personal required")
class Context(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="q02-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.scope = dict(principal_id="owner", project_id="project")
        self.files = FilePersonal.initialize(self.root / "selected.p30db", **self.scope)
        self.session = Session(**self.scope)
        self.other = Session("owner", "other")
        self.peer = Session("peer", "project")
        self.auth = FixtureAuthority()
        for who in (self.session, self.other, self.peer):
            self.auth.set_grant(who, read=True, write=True)
        self.path = self.root / "state.db"
        self.state = State(self.path, self.auth, create=True)
        self.addCleanup(lambda: self.state.close())
        self.state.create_project(self.session)
        self.state.create_project(self.other)
        self.name = "pkg/main.py"
        self.old = b"\xef\xbb\xbfimport helper as h\r\nfrom .stuff import x\r\nasync def target():\r\n    return 1\r\n"
        self.new = self.old.replace(b"return 1", b"return 32")
        self.previous = self.deliver(self.old)
        self.current = self.deliver(self.new)
        self.entries = {self.name: dict(current=self.current, previous=self.previous)}

    def deliver(self, data, files=None):
        files = files or self.files
        path = self.root / "explicit source.py"
        path.write_bytes(data)
        approval = files.approve_new(path, length=len(data), sha256=hashlib.sha256(data).hexdigest())
        receipt = files.deliver(approval)
        self.assertEqual(receipt["status"], "DELIVERED")
        path.unlink()
        return receipt

    def select(self, **changes):
        opts = dict(request_id="selection-1", expected_revision=0, entries=self.entries)
        return PersonalContext.select(self.state, self.session, self.files, **(opts | changes))

    def reopen(self):
        self.state.close()
        self.state = State(self.path, self.auth)

    def hold(self, reply):
        self.assertEqual(reply["status"], "HOLD")
        self.assertFalse(reply["retry"])
        self.assertNotIn("data", reply)
        self.assertNotIn("rows", reply)

    def test_four_queries_original_and_declared_pair_after_removal(self):
        extra = b"class Child:\n    def target(self): pass\nraise RuntimeError()\n"
        self.entries["pkg/other.py"] = dict(current=self.deliver(extra))
        ctx = self.select()
        self.entries.clear()  # caller mutation cannot change the retained request
        with patch("distillflow._file_personal_r30.read_source", side_effect=AssertionError):
            out = ctx.attach(self.state, self.session, self.files)
            self.assertEqual(out["status"], "COMMITTED")
            self.assertEqual(out["authorization"], "synthetic_fixture_only")
            self.assertEqual(out["selected_logical_bytes"], len(self.new + self.old + extra))
            self.assertFalse(out["model_called"] or out["measurement_qualified"])
            for k in ("physical_io_bytes", "provider_tokens", "cost", "LogBuffersLost"):
                self.assertIsNone(out[k])
            self.reopen()
            args = self.state, self.session
            row, = ctx.find(*args, label=self.name)["rows"]
            self.assertEqual(row["versions"]["current"]["sha256"], digest(self.new))
            self.assertEqual(row["versions"]["previous"]["logical_bytes"], len(self.old))
            self.assertEqual(row["declarations"]["symbols"], [("target", 3, 4)])
            self.assertEqual(row["declarations"]["imports"], [("helper", 1), (".stuff", 2)])
            for filters in (dict(symbol="target"), dict(imported="helper"),
                            dict(symbol="target", imported=".stuff")):
                self.assertEqual(ctx.find(*args, **filters)["rows"], [row])
            self.assertEqual(ctx.find(*args, symbol="Child")["rows"][0]["label"], "pkg/other.py")
            for dep in ("h", "x", "transitive"):
                self.assertEqual(ctx.find(*args, imported=dep)["status"], "UNKNOWN")
            pos = self.old.index(b"1")
            self.assertEqual(ctx.diff(*args, self.name)["change"],
                             dict(changed=True, previous=(pos, pos+1), current=(pos, pos+2)))
            self.assertEqual(ctx.read(*args, self.name)["data"], self.new)
            self.assertEqual(ctx.read(*args, self.name, version="previous")["data"], self.old)
            self.assertEqual(ctx.read(*args, self.name)["logical_bytes"], len(self.new))

    def test_unparsed_unsupported_unobserved_and_missing_version(self):
        for name, raw in (("bad.py", b"def broken("), ("opaque.py", b"\xff"),
                          ("huge.py", b"pass\n" * 300), ("other.js", b"class Fake: pass"),
                          ("cookie.py", b"# coding:utf-8\npass"), ("empty.py", b"")):
            self.entries[name] = dict(current=self.deliver(raw))
        ctx = self.select()
        args = self.state, self.session
        self.assertEqual(ctx.attach(*args, self.files)["status"], "COMMITTED")
        reply = ctx.find(*args, symbol="Fake")
        self.assertEqual(reply["coverage_elsewhere"], "UNKNOWN")
        self.assertEqual((reply["status"], reply["rows"]), ("UNKNOWN", []))
        self.assertEqual({r["label"]: r["reason"] for r in reply["unknown"]},
                         {"bad.py": "UNPARSED", "opaque.py": "UNPARSED", "huge.py": "UNPARSED",
                          "cookie.py": "UNPARSED", "other.js": "UNSUPPORTED"})
        self.assertEqual(ctx.read(*args, "opaque.py")["data"], b"\xff")
        self.assertEqual(ctx.read(*args, "empty.py")["data"], b"")
        for result in (ctx.find(*args, label="absent.py"), ctx.diff(*args, "bad.py"),
                       ctx.read(*args, "opaque.py", version="previous"), ctx.read(*args, "absent.py")):
            self.assertEqual(result["status"], "UNKNOWN")
            self.assertNotIn("data", result)
        self.hold(ctx.read(*args, "../outside.py"))

    def test_scope_foreign_last_receipt_revocation_and_mode_before_any_custody(self):
        ctx = self.select()
        foreign = FilePersonal.initialize(self.root / "other.p30db", principal_id="owner", project_id="other")
        outside = self.deliver(b"unrelated", foreign)
        recovery = FilePersonal(self.files.installation, mode=FileMode.RECOVERY, **self.scope)
        with patch.object(FilePersonal, "read", side_effect=AssertionError) as read:
            for who in (self.other, self.peer, Session("", "project"), None):
                self.hold(ctx.attach(self.state, who, self.files))
                self.hold(ctx.reconcile(self.state, who))
            self.hold(ctx.attach(self.state, self.session, foreign))
            self.hold(ctx.attach(self.state, self.session, recovery))
            with self.assertRaises(ValueError):
                self.select(entries=self.entries | {"z.py": dict(current=outside)})
            bad = dict(self.current, receipt=dict(self.current["receipt"], project=outside["project"]))
            with self.assertRaises(ValueError):
                self.select(entries=self.entries | {"z.py": dict(current=bad)})
            for grants in (dict(read=True), dict(write=True), {}):
                self.auth.set_grant(self.session, **grants)
                self.hold(ctx.attach(self.state, self.session, self.files))
                with self.assertRaises(StateError):
                    self.select()
            read.assert_not_called()

    def test_bounds_and_ambiguous_selection_before_read(self):
        big = self.deliver(b"x" * 8193)
        with patch.object(FilePersonal, "read", side_effect=AssertionError):
            for entries in ({}, {"bad.py": dict(current={"status": "UNKNOWN"})},
                            {"bad.py": dict(current=big)}, {"bad.py": dict(current=self.previous,
                            previous=self.previous)}, {"../x.py": dict(current=self.current)},
                            {"X.py": dict(current=self.current), "x.py": dict(current=self.previous)},
                            {"x.py": dict(previous=self.previous)},
                            {str(i): dict(current=self.current) for i in range(9)}):
                with self.assertRaises(ValueError):
                    self.select(entries=entries)
            with self.assertRaises(StateError):
                self.select(expected_revision=False)
            with self.assertRaises(ValueError):
                self.select(request_id="")
        self.assertEqual(self.state.revision(self.session), 0)

    def test_revoked_between_versions_stops_before_next_read_and_commit(self):
        ctx = self.select()
        read = self.files.read

        def revoke_after_first(proof):
            raw = read(proof)
            self.auth.set_grant(self.session, read=True)
            return raw

        with patch.object(self.files, "read", side_effect=revoke_after_first) as observed:
            self.hold(ctx.attach(self.state, self.session, self.files))
            observed.assert_called_once_with(self.current)
        self.assertEqual(self.state.revision(self.session), 0)
        self.assertEqual(self.state.read_command_history(self.session), [])

    def interrupt(self, ctx, cut):
        submit = self.state.submit
        seen = []

        def fault(stage):
            seen.append(stage)
            if stage == cut:
                raise ConnectionError("reply lost")

        with patch.object(self.state, "submit", side_effect=lambda s, c: submit(s, c, fault=fault)):
            self.hold(ctx.attach(self.state, self.session, self.files))
        self.assertEqual(seen[-1], cut)

    def test_lost_reply_read_only_reopen_exact_history_after_later_write(self):
        ctx = self.select()
        pin = self.root / "request.bin"
        pin.write_bytes(ctx.manifest)
        self.interrupt(ctx, "after_commit")
        self.state.submit(self.session, Command("1", "later", "owner", "project", "1",
                          "put_record", dict(id="later", category="memory", body={})))
        self.reopen()
        ctx = PersonalContext(pin.read_bytes())
        args = self.state, self.session
        changes = self.state._db.total_changes
        self.state._db.execute("PRAGMA query_only=ON")
        with patch.object(self.state, "submit", side_effect=AssertionError), \
             patch.object(FilePersonal, "_execute", side_effect=AssertionError), \
             patch("distillflow._file_personal_r30.read_source", side_effect=AssertionError):
            self.assertEqual(ctx.reconcile(*args)["revision"], 1)
            self.assertEqual(ctx.read(*args, self.name)["data"], self.new)
            self.assertEqual(ctx.find(*args, symbol="target")["status"], "MATCH")
            self.hold(ctx.attach(*args, self.files))
            for change in (dict(request_id="different"), dict(expected_revision=1),
                           dict(generation=2), dict(lineage="wrong"), dict(expected_revision=False),
                           dict(entries={"other.py": self.entries[self.name]}),
                           dict(entries={self.name: dict(current=self.previous, previous=self.current)})):
                wrong = PersonalContext(canonical(json.loads(ctx.manifest) | change))
                self.hold(wrong.reconcile(*args))
            self.state._db.execute("BEGIN")
            try:
                self.hold(ctx.reconcile(*args))
            finally:
                self.state._db.execute("ROLLBACK")
            self.assertEqual(self.state._db.total_changes, changes)
            self.assertEqual(self.state.revision(self.session), 2)
            self.assertEqual(len(self.state.read_command_history(self.session)), 2)
            statements = []
            self.state._db.set_trace_callback(statements.append)
            for wrong in (self.other, self.peer, None):
                self.hold(ctx.read(self.state, wrong, self.name))
            self.auth.set_grant(self.session, write=True)
            self.hold(ctx.read(*args, self.name))
            self.assertEqual(statements, [])

    def test_rollback_missing_commit_and_competing_cas(self):
        ctx = self.select()
        other = self.select(request_id="competing")
        self.interrupt(ctx, "before_commit")
        self.reopen()
        args = self.state, self.session
        self.hold(ctx.reconcile(*args))
        self.assertEqual(self.state.revision(self.session), 0)
        self.assertEqual(other.attach(*args, self.files)["status"], "COMMITTED")
        with patch.object(FilePersonal, "read", side_effect=AssertionError):
            self.hold(ctx.attach(*args, self.files))
            self.hold(ctx.reconcile(*args))
            with self.assertRaises(ValueError):
                self.select(request_id="competing", expected_revision=1)
        self.assertEqual(self.state.revision(self.session), 1)

    def test_well_formed_but_forged_delivery_rejected_by_real_custody(self):
        body = dict(self.current["receipt"], reservation="e" * 64)
        fake = dict(self.current, receipt=body, receipt_sha256=digest(canonical(body)))
        ctx = self.select(entries={self.name: dict(current=fake)})
        with patch.object(self.files, "read", wraps=self.files.read) as read:
            self.hold(ctx.attach(self.state, self.session, self.files))
            read.assert_called_once_with(fake)
        self.assertEqual(self.state.revision(self.session), 0)

    def test_tampered_request_result_and_original_never_expose_partial_content(self):
        ctx = self.select()
        args = self.state, self.session
        self.assertEqual(ctx.attach(*args, self.files)["status"], "COMMITTED")
        db = self.state._db
        blob, = db.execute("SELECT bytes FROM artifact").fetchone()
        request, result = db.execute("SELECT request_hash,result FROM command").fetchone()
        source, acl = db.execute("SELECT source,acl_revision FROM artifact").fetchone()
        corrupt = blob[:-1] + b"!"
        for sql, values in (("UPDATE command SET request_hash=?", ("0"*64,)),
                            ("UPDATE command SET result=?", (b"{}",)),
                            ("UPDATE artifact SET bytes=?,digest=?", (corrupt, digest(corrupt))),
                            ("UPDATE artifact SET source=?", ("other",)),
                            ("UPDATE artifact SET acl_revision=0", ())):
            db.execute(sql, values)
            self.hold(ctx.find(*args, symbol="target"))
            self.hold(ctx.read(*args, self.name))
            self.hold(ctx.reconcile(*args))
            # Restore the isolated test's original rows for the next independent mutation.
            if "request_hash" in sql:
                db.execute("UPDATE command SET request_hash=?", (request,))
            elif "result" in sql:
                db.execute("UPDATE command SET result=?", (result,))
            else:
                db.execute("UPDATE artifact SET bytes=?,digest=?,source=?,acl_revision=?",
                           (blob, digest(blob), source, acl))
            self.assertEqual(ctx.reconcile(*args)["status"], "COMMITTED")

        # Even internally consistent artifact and command hashes cannot replace
        # the per-version digest in the caller's independent manifest.
        payload = dict(id="q02:selection-1", bytes_hex=corrupt.hex(),
                       content_type="application/vnd.distillflow.personal-context.v1",
                       source=source, retention_class="synthetic_local_only")
        updated = digest(canonical(dict(kind="put_artifact", expected_revision="0", payload=payload)))
        db.execute("UPDATE artifact SET bytes=?,digest=?", (corrupt, digest(corrupt)))
        db.execute("UPDATE command SET request_hash=?", (updated,))
        self.hold(ctx.read(*args, self.name))
        self.hold(ctx.reconcile(*args))
