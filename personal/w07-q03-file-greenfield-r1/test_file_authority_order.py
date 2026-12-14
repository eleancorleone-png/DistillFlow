import tempfile
import sqlite3
from contextlib import closing
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
import unittest
from file_authority_order import Authority

def p(n): return bytes([n])*32
class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"state.db"
        self.a=Authority.create_new(self.path,p(1))
        self.assertEqual(self.a.grant(p(2),p(3),0,100,now=lambda: 4,floor=0),1)
    def step(self,s,n,now=5,floor=0):
        return self.a.step(s,p(2),p(3),p(n),now=lambda: now,floor=floor)
    def test_success_and_no_replay(self):
        for i, phase in enumerate(("borrow","before_read","after_read"),2):
            self.assertEqual(self.step(phase,i+3),i)
        self.assertIsNone(self.step("before_read",10))
        self.assertIsNone(self.step("after_read",11))
        self.assertIsNone(self.a.revoke(p(2),p(3),now=lambda: 6,floor=4))
    def test_revoked_before_read(self):
        self.assertEqual(self.step("borrow",8),2)
        self.assertEqual(self.a.revoke(p(2),p(3),now=lambda: 6,floor=2),3)
        self.assertIsNone(self.step("before_read",9,7))
    def test_revoked_after_read_admission(self):
        self.step("borrow",8)
        self.assertEqual(self.step("before_read",9),3)
        self.a.revoke(p(2),p(3),now=lambda: 6,floor=3)
        self.assertIsNone(self.step("after_read",10,7))
    def test_epoch_expiry_clock_and_missing_store(self):
        wrong=Authority(self.path,p(9))
        self.assertIsNone(wrong.step("borrow",p(2),p(3),p(8),now=lambda: 5,floor=0))
        self.assertIsNone(self.step("borrow",10,100))
        self.assertIsNone(self.step("borrow",10,3))
        self.assertIsNone(self.step("borrow",10,5,2))
        absent=self.path.with_name("absent.db")
        self.assertIsNone(Authority(absent,p(1)).revoke(p(2),p(3),now=lambda: 5,floor=0))
        self.assertFalse(absent.exists())
    def test_waiting_reads_do_not_start_again_after_reopen(self):
        self.step("borrow",8)
        self.step("before_read",9)
        self.a=Authority(self.path,p(1))
        self.assertIsNone(self.step("before_read",10,floor=3))
        self.assertEqual(self.a.revoke(p(2),p(3),now=lambda: 6,floor=3),4)
        self.assertIsNone(self.step("after_read",11,7))
    def test_single_atomic_admission_and_revoke(self):
        self.step("borrow",8)
        pool=ThreadPoolExecutor(max_workers=9)
        with pool:
            b=Barrier(9)
            def race(i):
                b.wait()
                if i==8: return self.a.revoke(p(2),p(3),now=lambda: 6,floor=2)
                return self.step("before_read",20+i,6,2)
            out=list(pool.map(race,range(9)))
        self.assertIn(out[-1],(3,4))
        self.assertLessEqual(sum(x is not None for x in out[:-1]),1)
        self.assertIsNone(self.step("after_read",12,7))
    def test_wrong_scope_and_replayed_challenge(self):
        self.assertIsNone(self.a.step("borrow",p(2),p(9),p(8),now=lambda: 5,floor=0))
        self.assertEqual(self.step("borrow",8),2)
        self.assertIsNone(self.step("before_read",8))
        self.assertEqual(self.step("before_read",9),3)
    def test_expired_while_waiting_for_write_lock(self):
        locked=sqlite3.connect(self.path)
        self.addCleanup(locked.close)
        locked.execute("BEGIN IMMEDIATE")
        started=Event()
        advanced=Event()
        samples=[]
        def clock():
            with closing(sqlite3.connect(self.path,timeout=0)) as other:
                try:
                    other.execute("BEGIN IMMEDIATE")
                except sqlite3.OperationalError:
                    samples.append(advanced.is_set())
                else:
                    samples.append(False)
            return 100 if advanced.is_set() else 5
        def worker():
            started.set()
            return self.a.step("borrow",p(2),p(3),p(8),now=clock,floor=1)
        with ThreadPoolExecutor(max_workers=1) as executor:
            pending=executor.submit(worker)
            try:
                self.assertTrue(started.wait(1))
                advanced.set()
            finally:
                locked.rollback()
            self.assertIsNone(pending.result(timeout=5))
        self.assertEqual(samples,[True])
        self.assertEqual(self.step("borrow",9),2)
    def test_no_reprovision(self):
        with self.assertRaises(FileExistsError):
            Authority.create_new(self.path,p(2))
if __name__=="__main__": unittest.main(verbosity=2)
