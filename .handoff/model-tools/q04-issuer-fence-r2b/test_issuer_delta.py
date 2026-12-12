import copy,sys,unittest
from dataclasses import replace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import issuer_delta as d
from custody import CTX,HOLD
def fresh(pin,op,pipe):
    pipe.send(op(pin))
    pipe.close()
def process(pin,op):
    a,b=CTX.Pipe(False)
    p=CTX.Process(target=fresh,args=(pin,op,b))
    p.start(); p.join(15)
    if p.exitcode!=0: raise AssertionError(p.exitcode)
    return a.recv()
class Delta(unittest.TestCase):
    def test_stale_writer(self):
        with d.fixture() as (p,w):
            stale=copy.copy(w)
            self.assertEqual(process(p,d.revoke),'SYNTHETIC_REVOKED')
            self.assertEqual(d.consume(p,stale),HOLD)
            self.assertEqual(process(p,d.inspect),(HOLD,('R',),0,True))
    def test_commit_revoke(self):
        with d.fixture() as (p,w):
            stale=copy.copy(w)
            self.assertEqual(d.consume(p,w),'SYNTHETIC_COMMIT_ONLY')
            self.assertEqual(d.consume(p,stale),HOLD)
            self.assertEqual(process(p,d.revoke),'SYNTHETIC_REVOKED')
            self.assertEqual(process(p,d.inspect),(HOLD,('P','C','R'),1,True))
            self.assertEqual(d.revoke(p),HOLD)
    def test_unknown(self):
        for fault,rows in [('after_intent',0),('before_commit',0),('lost_ack',1)]:
            with d.fixture() as (p,w):
                stale=copy.copy(w)
                self.assertEqual(d.consume(p,w,fault),HOLD)
                self.assertEqual(process(p,d.inspect),(HOLD,('P',),rows,False))
                self.assertEqual(d.consume(p,stale),HOLD)
                self.assertEqual(process(p,d.revoke),'SYNTHETIC_REVOKED')
                self.assertEqual(d.inspect(p),(HOLD,('P','R'),rows,True))
    def test_unbound(self):
        with d.fixture() as (p,w):
            wrong=replace(p,epoch='0'*64)
            self.assertEqual(d.inspect(wrong),d.UNKNOWN)
            self.assertEqual(d.consume(wrong,w),HOLD)
            self.assertEqual(d.revoke(wrong),HOLD)
            p.fence.unlink()
            self.assertEqual(d.inspect(p),d.UNKNOWN)
            self.assertEqual(d.consume(p,w),HOLD)
            self.assertFalse(p.fence.exists())
    def test_malformed(self):
        with d.fixture() as (p,w):
            with d.closing(d.c._connect(p.fence,'rw')) as db:
                db.execute("INSERT INTO fence VALUES(1,'C')")
            self.assertEqual(d.inspect(p),d.UNKNOWN)
            self.assertEqual(d.consume(p,w),HOLD)
if __name__=='__main__': unittest.main(verbosity=2)
