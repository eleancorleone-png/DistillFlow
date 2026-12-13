"""Run from here: python -B -m unittest -v test_lease. No network or host dependencies."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace, fields
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

import lease_core as t


class LeaseTests(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = d.name
        self.p = t.issue(self.folder)
        self.s = self.p.scope

    def state(self, status, n):
        self.assertEqual(t.reconcile(self.p), (status,n))

    def use(self, **kw):
        return t.claim_at_use(self.p,self.s,**kw)

    def test_issue_not_effect(self):
        self.state('ISSUED_ONLY',0)
        with self.assertRaises(FileExistsError):
            t.issue(self.folder)
        self.state('ISSUED_ONLY',0)

    def test_drift(self):
        for field in fields(self.s):
            with self.subTest(field=field.name):
                val = getattr(self.s,field.name)
                changed = replace(self.s, **{field.name:val+1 if type(val) is int else val+'x'})
                self.assertEqual(t.claim_at_use(self.p,changed),'DENY_SCOPE')
                self.assertEqual(t.claim_at_use(replace(self.p,scope=changed),changed), t.HOLD)
        self.state('ISSUED_ONLY',0)

    def test_exclusive_deadline(self):
        for tick in (self.s.start-1,self.s.expiry,self.s.expiry+1):
            with patch.object(t.time,'monotonic_ns',return_value=tick):
                self.assertEqual(self.use(),'DENY_TIME')
        self.state('ISSUED_ONLY',0)

    def test_expired_after_intent(self):
        with patch.object(t.time,'monotonic_ns',side_effect=[self.s.start,self.s.expiry]):
            self.assertEqual(self.use(),t.HOLD)
        self.state(t.HOLD,0)

    def test_duplicate_known_outcome(self):
        self.assertEqual(self.use(),'TEST_MARKER_COMMITTED')
        self.assertEqual(self.use(),'DENY_SPENT')
        self.state('MARKER_ONLY',1)

    def test_two_workers_single_winner(self):
        b = Barrier(2,timeout=5)
        def worker():
            b.wait()
            return self.use()
        with ThreadPoolExecutor(max_workers=2) as pool:
            pair = [pool.submit(worker) for i in range(2)]
            result = [f.result(timeout=20) for f in pair]
        self.assertEqual(result.count('TEST_MARKER_COMMITTED'),1)
        self.assertTrue(set(result) <= {t.HOLD,'DENY_SPENT','TEST_MARKER_COMMITTED'})
        self.state('MARKER_ONLY',1)

    def test_revoked(self):
        self.assertEqual(t.revoke(self.p),'REVOKED')
        self.assertEqual(t.revoke(self.p),'ALREADY_REVOKED')
        self.assertEqual(self.use(),'DENY_REVOKED')
        self.state('REVOKED',0)

    def test_revoked_after_intent(self):
        self.assertEqual(self.use(fault='revoke_between'),'DENY_REVOKED')
        self.state('REVOKED',0)

    def test_revoked_after_marker(self):
        self.assertEqual(self.use(),'TEST_MARKER_COMMITTED')
        self.assertEqual(t.revoke(self.p),'REVOKED_AFTER_MARKER')
        self.state('MARKER_THEN_REVOKED',1)

    def test_lost_ack_read_only(self):
        self.assertEqual(self.use(fault='lost_ack'),t.HOLD)
        with patch.object(t,'_append',side_effect=AssertionError('unexpected append')):
            self.state('MARKER_ONLY',1)
            self.state('MARKER_ONLY',1)

    def test_interrupted(self):
        self.assertEqual(self.use(fault='interrupted'),t.HOLD)
        self.state(t.HOLD,0)

    def test_half_commit(self):
        self.assertEqual(self.use(fault='before_commit'),t.HOLD)
        self.state(t.HOLD,0)

    def test_missing_current(self):
        self.p.current.unlink()
        self.assertEqual(self.use(),t.HOLD)
        self.state(t.HOLD,None)
        self.assertFalse(self.p.current.exists())

    def test_one_sided_rollback(self):
        start = self.p.journal.read_bytes()
        self.assertEqual(self.use(),'TEST_MARKER_COMMITTED')
        self.p.journal.write_bytes(start)
        self.state(t.HOLD,None)
        self.assertEqual(self.use(),t.HOLD)

    def test_one_sided_witness_rollback(self):
        start = self.p.current.read_bytes()
        self.assertEqual(t.revoke(self.p),'REVOKED')
        self.p.current.write_bytes(start)
        self.state(t.HOLD,None)
        self.assertEqual(self.use(),t.HOLD)

    def test_marker_omission(self):
        self.assertEqual(self.use(),'TEST_MARKER_COMMITTED')
        with closing(sqlite3.connect(self.p.journal)) as db:
            db.execute('DELETE FROM effect')
            db.commit()
        self.state(t.HOLD,None)

    def test_same_controller_limit(self):
        # Negative control: a common rollback leaves no evidence of prior use.
        before = [f.read_bytes() for f in (self.p.journal, self.p.current)]
        self.assertEqual(self.use(),'TEST_MARKER_COMMITTED')
        for f, data in zip((self.p.journal,self.p.current),before):
            f.write_bytes(data)
        self.state('ISSUED_ONLY',0)
        # Do NOT issue or use again. No claim of independent custody.


if __name__ == '__main__':
    unittest.main()
