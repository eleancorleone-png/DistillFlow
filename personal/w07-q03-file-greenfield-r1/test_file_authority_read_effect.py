import hashlib
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from file_authority_order import Authority

def p(n): return bytes([n])*32

class ReadEffect(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.db=self.root/"grant.db"
        self.a=Authority.create_new(self.db,p(1))
        self.payload=b"synthetic ordinary Windows original"
        self.digest=hashlib.sha256(self.payload).digest()
        original=self.root/"original.dat"
        original.write_bytes(self.payload)
        self.handle=original.open("rb")
        self.addCleanup(self.handle.close)
        self.assertEqual(self.a.grant(p(2),p(3),0,20,now=lambda:1,floor=0),1)
        self.assertEqual(self.a.step("borrow",p(2),p(3),p(4),now=lambda:2,floor=1),2)
    def effect(self,now=lambda:4,digest=None):
        return self.a.read_held_once(p(2),p(3),p(5),p(6),self.handle.fileno(),
                                    len(self.payload),digest or self.digest,now=now,floor=2)
    def cursor(self): return os.lseek(self.handle.fileno(),0,os.SEEK_CUR)
    def receipt(self):
        with closing(sqlite3.connect(self.db)) as db:
            return db.execute("SELECT size,sha256 FROM verified_read").fetchall()
    def test_read_durable_digest_and_no_retry(self):
        self.assertEqual(self.effect(),4)
        self.assertEqual(self.cursor(),len(self.payload))
        self.assertEqual(self.receipt(),[(len(self.payload),self.digest)])
        self.handle.seek(0)
        self.a=Authority(self.db,p(1))
        self.assertIsNone(self.effect())
        self.assertEqual(self.cursor(),0)
    def test_revoke_commit_between_intent_and_effect_no_bytes_read(self):
        admit=self.a._begin_read_effect
        def revoke_after_intent(*args,**kwargs):
            ordinal=admit(*args,**kwargs)
            self.assertEqual(self.a.revoke(p(2),p(3),now=lambda:4,floor=ordinal),4)
            return ordinal
        self.a._begin_read_effect=revoke_after_intent
        self.assertIsNone(self.effect())
        self.assertEqual(self.cursor(),0)
        self.assertEqual(self.receipt(),[])
    def test_generic_after_cannot_settle_real_intent(self):
        admit=self.a._begin_read_effect
        def try_bypass(*args):
            ordinal=admit(*args)
            self.assertIsNone(self.a.step("after_read",p(2),p(3),p(10),now=lambda:4,floor=ordinal))
            self.assertEqual(self.receipt(),[])
            return ordinal
        self.a._begin_read_effect=try_bypass
        self.assertEqual(self.effect(),4)

    def test_writer_serialization_during_actual_read(self):
        count=0
        def clock():
            nonlocal count
            count+=1
            if count==3:
                self.assertEqual(self.cursor(),len(self.payload))
                with closing(sqlite3.connect(self.db,timeout=0)) as competing:
                    with self.assertRaises(sqlite3.OperationalError):
                        competing.execute("BEGIN IMMEDIATE")
            return 4
        self.assertEqual(self.effect(clock),4)
        self.assertEqual(count,3)
    def test_digest_mismatch_and_expiry_do_not_release_or_repeat(self):
        self.assertIsNone(self.effect(digest=p(9)))
        self.assertEqual(self.receipt(),[])
        self.handle.seek(0)
        self.assertIsNone(self.effect())
        self.assertEqual(self.cursor(),0)
    def test_expired_after_io_no_success_record(self):
        times=iter((4,4,20))
        self.assertIsNone(self.effect(lambda:next(times)))
        self.assertGreater(self.cursor(),0)
        self.assertEqual(self.receipt(),[])

if __name__=="__main__":unittest.main(verbosity=2)
