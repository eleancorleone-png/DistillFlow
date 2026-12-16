"""W12 synthetic read projection; independently observe SQL and denial boundaries."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from distillflow.contracts import Command
from distillflow.recovery import restore_backup
from distillflow.state import FixtureAuthority, Session, State, StateError, canonical, digest
from distillflow.workspace import read_workspace_summary


class PrivateWorkspaceSummaryTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.scratch = Path(td.name)
        self.authority = FixtureAuthority()
        self.owner = Session("fixture-owner", "fixture-project")
        self.peer = Session("fixture-peer", "fixture-project")
        self.foreign = Session("fixture-owner", "fixture-other-project")
        for actor in (self.owner, self.peer):
            self.authority.set_grant(actor, read=True, write=True, backup=True)
        self.db = State(self.scratch / "fixture.sqlite", self.authority, create=True)
        self.addCleanup(self.db.close)
        self.db.create_project(self.owner)

    def record(self, actor, selected, body="PRIVATE-BODY-SENTINEL"):
        self.db.submit(actor, Command("1", selected, actor.principal_id, actor.project_id,
                                    str(self.db.revision(actor)), "put_record",
                                    {"category":"history", "id":"record-for-"+actor.principal_id,
                                     "body":{"secret":body}}))

    def test_revision_exact_own_membership_and_no_identifier_echo(self):
        selected = "fixture-report 'quoted'; review_%"
        self.assertEqual(read_workspace_summary(self.db, self.owner), {"schema_version":"1","revision":0})
        absent = {"schema_version":"1", "revision":1, "command_recorded":False}
        self.record(self.peer, selected)
        self.assertEqual(read_workspace_summary(self.db, self.owner, selected), absent)
        self.assertEqual(read_workspace_summary(self.db, self.owner, "fixture-missing"), absent)
        self.record(self.owner, selected)
        summary = read_workspace_summary(self.db, self.owner, selected)
        self.assertEqual(summary, {"schema_version":"1","revision":2,"command_recorded":True})
        self.assertNotIn(selected, str(summary))
        self.assertNotIn(self.owner.principal_id, str(summary))
        self.assertFalse(read_workspace_summary(self.db, self.owner, selected[:-1])["command_recorded"])

    def test_single_select_does_not_access_raw_result_or_any_other_body(self):
        self.record(self.owner, "fixture-own")
        trace, cols = [], []
        changes = self.db._db.total_changes
        allowed = {("project","id"), ("project","revision"), ("command","project"),
                   ("command","principal"), ("command","id")}

        def restrict_sql(action, table, column, *_):
            if action == sqlite3.SQLITE_READ:
                cols.append((table, column))
                return sqlite3.SQLITE_OK if (table, column) in allowed else sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK if action == sqlite3.SQLITE_SELECT else sqlite3.SQLITE_DENY
        self.db._db.set_authorizer(restrict_sql)
        self.db._db.set_trace_callback(trace.append)
        try:
            result = read_workspace_summary(self.db, self.owner, "fixture-own")
        finally:
            self.db._db.set_trace_callback(None)
            self.db._db.set_authorizer(None)
        self.assertEqual(set(cols), allowed)
        self.assertEqual(len(trace), 1)
        self.assertIn("EXISTS", trace[0])
        self.assertTrue(result["command_recorded"])
        self.assertEqual(self.db._db.total_changes, changes)
        self.assertNotIn("PRIVATE-BODY-SENTINEL", str(result))

    def test_revoked_foreign_and_real_restricted_copy_denied_before_sql(self):
        self.record(self.owner, "fixture-own")
        backup = self.db.backup_project(self.owner)
        target = self.scratch / "restricted.sqlite"
        restore_backup(backup, self.authority, self.owner, target,
                       expected_digest=digest(canonical(backup)))
        before = digest(target.read_bytes())
        changes = self.db._db.total_changes
        with closing(State(target, self.authority, restricted=True)) as restricted:
            trace = []
            restricted._db.set_trace_callback(trace.append)
            with self.assertRaisesRegex(StateError, "^denied$"):
                read_workspace_summary(restricted, self.owner, "fixture-own")
            self.assertEqual(trace, [])
        self.assertEqual(digest(target.read_bytes()), before)
        with self.assertRaisesRegex(StateError, "^denied$"):
            read_workspace_summary(self.db, self.foreign, "fixture-own")
        self.authority.set_grant(self.owner, read=False)
        with self.assertRaisesRegex(StateError, "^denied$"):
            read_workspace_summary(self.db, self.owner, "fixture-own")
        denied = [r for r in self.authority.fixture_audit()
                  if r["action"]=="read" and r["outcome"]=="denied"]
        self.assertTrue(any(r["reason"]=="workspace_unavailable" for r in denied))
        self.assertTrue(any(r["reason"]=="acl_denied" for r in denied))
        self.assertEqual(self.db._db.total_changes, changes)

    def test_after_select_current_authority_is_rechecked(self):
        self.record(self.owner, "fixture-own")
        def revoke_after_enter(statement):
            if "EXISTS" in statement:
                self.authority.set_grant(self.owner, read=False)
        self.db._db.set_trace_callback(revoke_after_enter)
        try:
            with self.assertRaisesRegex(StateError, "^denied$"):
                read_workspace_summary(self.db, self.owner, "fixture-own")
        finally:
            self.db._db.set_trace_callback(None)

    def test_selector_invalid_does_not_run_sql(self):
        trace = []
        self.db._db.set_trace_callback(trace.append)
        try:
            for selector in (False, "", " ", chr(0), "é"*200, chr(0xDFFF), "x"*257):
                with self.subTest(selector=repr(selector)):
                    with self.assertRaisesRegex(StateError, "^workspace_command_id$"):
                        read_workspace_summary(self.db, self.owner, selector)
        finally:
            self.db._db.set_trace_callback(None)
        self.assertEqual(trace, [])
