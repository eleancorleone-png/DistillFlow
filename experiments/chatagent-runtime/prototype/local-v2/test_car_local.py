import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from car_local import Store, Halt, verify_readback

class Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name)/"car.db"
        self.now = 100
        self.s = Store(self.p,"alice", lambda:self.now)
        self.task = self.s.put("alice")
    def claim(self):
        return self.s.claim("alice",self.task)
    def run_fixed(self):
        t = self.claim()
        n,p = self.s.run("alice",self.task,t,"fixed_sum_v1")
        return t,n,p
    def test_complete_and_independent_readback(self):
        t,n,p = self.run_fixed()
        sha = self.s.submit("alice",self.task,t,n,p)
        self.assertEqual(verify_readback(self.p,self.task,sha)["result"],10)
    def test_duplicate_receipt_after_reopen(self):
        t,n,p = self.run_fixed()
        sha = self.s.submit("alice",self.task,t,n,p)
        self.assertEqual(Store(self.p,"alice").submit("alice",self.task,t,n,p),sha)
        with sqlite3.connect(self.p) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0],1)
    def test_other_owner_refused(self):
        with self.assertRaisesRegex(Halt,"owner_mismatch"):
            Store(self.p,"bob")
        with self.assertRaisesRegex(Halt,"not_authorized"):
            self.s.claim("bob",self.task)
    def test_expiry_no_reclaim(self):
        t = self.s.claim("alice",self.task,2)
        self.now += 2
        with self.assertRaisesRegex(Halt,"run_refused"):
            self.s.run("alice",self.task,t,"fixed_sum_v1")
        with self.assertRaisesRegex(Halt,"not_queued"): self.claim()
    def test_subsecond_clock_keeps_full_lease(self):
        self.now=100.9
        token=self.s.claim("alice",self.task,1)
        self.now=101.8
        self.assertEqual(self.s.run("alice",self.task,token,"fixed_sum_v1")[0],10)
    def test_phase_recovery_no_secret_or_reexecution(self):
        t,n,p=self.run_fixed()
        self.assertEqual(self.s.observe_phase("alice",self.task),"ran")
        self.now+=60
        self.assertEqual(self.s.observe_phase("alice",self.task),"expired_hold")
    def test_refuse_legacy_schema_without_upgrade(self):
        p=self.p.with_name("old.db")
        with sqlite3.connect(p) as db: db.execute("CREATE TABLE tasks (legacy INTEGER)")
        with self.assertRaisesRegex(Halt,"unsupported_ledger_schema"): Store(p,"alice")
        with sqlite3.connect(p) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],0)
    def test_replay_rejects_tampered_receipt(self):
        t,n,p=self.run_fixed()
        sha=self.s.submit("alice",self.task,t,n,p)
        with sqlite3.connect(self.p) as db:
            db.execute("UPDATE receipts SET body=? WHERE task=?", ("broken",self.task))
        with self.assertRaisesRegex(Halt,"receipt_mismatch"): self.s.submit("alice",self.task,t,n,p)
        with self.assertRaisesRegex(Halt,"receipt_mismatch"): verify_readback(self.p,self.task,sha)
    def test_no_second_run(self):
        t,_,_ = self.run_fixed()
        with self.assertRaisesRegex(Halt,"run_refused"):
            self.s.run("alice",self.task,t,"fixed_sum_v1")
    def test_allowlist(self):
        t = self.claim()
        with self.assertRaisesRegex(Halt,"action_not_allowed"):
            self.s.run("alice",self.task,t,"shell")
    def test_wrong_result_or_wrong_proof(self):
        t,n,p = self.run_fixed()
        for n2,p2 in [(n+1,p),(n,"0"*64)]:
            with self.assertRaisesRegex(Halt,"result_mismatch"):
                self.s.submit("alice",self.task,t,n2,p2)
    def test_cross_task_lease_rejected(self):
        t = self.claim()
        other = self.s.put("alice")
        self.s.claim("alice",other)
        with self.assertRaisesRegex(Halt,"invalid_lease"):
            self.s.run("alice",other,t,"fixed_sum_v1")
    def test_two_concurrent_claims_one_winner(self):
        def attempt(_):
            try: self.claim(); return True
            except Halt: return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt,range(8))),1)
    def test_concurrent_receipts_one_row(self):
        t,n,p = self.run_fixed()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:self.s.submit("alice",self.task,t,n,p),range(8)))
        self.assertEqual(len(set(results)),1)
        with sqlite3.connect(self.p) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0],1)
    def test_late_finalize_rejected(self):
        t,n,p = self.run_fixed()
        self.now += 60
        with self.assertRaisesRegex(Halt,"receipt_refused"):
            self.s.submit("alice",self.task,t,n,p)
    def test_tamper_rejected(self):
        t,n,p = self.run_fixed()
        sha=self.s.submit("alice",self.task,t,n,p)
        with sqlite3.connect(self.p) as db:
            db.execute("UPDATE receipts SET body=? WHERE task=?",(b"{}",self.task))
        with self.assertRaisesRegex(Halt,"receipt_mismatch"):
            verify_readback(self.p,self.task,sha)
    def test_absent_ledger_read_does_not_create(self):
        p = self.p.with_name("missing.db")
        with self.assertRaises(sqlite3.OperationalError): verify_readback(p,self.task,"0"*64)
        self.assertFalse(p.exists())

if __name__ == "__main__":
    unittest.main()
