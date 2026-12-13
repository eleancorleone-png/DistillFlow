"""Unittest: isolated synthetic database only. No native calls or real grants."""
from contextlib import closing
from dataclasses import replace
import multiprocessing as mp
from pathlib import Path
import sqlite3
import tempfile
import unittest
import nc05_consume as f

ORIGINAL = b"synthetic unsigned input"


def digest(x):
    return f.sha256(x.encode()).digest()


def setup(root):
    p = f.Pins(1, bytes.fromhex(f.PROFILE), bytes.fromhex(f.SCHEDULE),
               *(digest(str(i)) for i in range(11)),
               f.sha256(ORIGINAL).digest(), 4, 10, 20)
    path = Path(root).resolve() / "synthetic.sqlite"
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as db:
        db.execute(f.DDL)
        db.execute("INSERT INTO nc05 VALUES(1,?,4,0,'READY',NULL,NULL)",(f._binding(p),))
        db.commit()
    st = path.stat()
    return f.StorePin(str(path),st.st_dev,st.st_ino),p


def use(s,p,t=12):
    return f.consume(s,p,ORIGINAL,lambda:t)


def worker(s,p,start,send):
    start.wait(10)
    send.send(use(s,p))
    send.close()


def stop_at_pending(s,p):
    # Exit this synthetic test child after the PENDING commit only.
    import os
    f.consume(s,p,ORIGINAL,lambda:os._exit(17))


def lost_ack(s,p):
    use(s,p)  # caller receives no result


class T(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s,self.p = setup(tmp.name)

    def held(self,d):
        self.assertTrue(d["state"].startswith("HOLD"))
        self.assertIsNone(d["record_sha256"])
        self.assertFalse(any(d[k] for k in ("authority","dispatch","retry","qualified")))

    def test_once(self):
        r = use(self.s,self.p,10)
        self.assertEqual(r["state"],"CONSUMED_RECORD_ONLY")
        self.assertEqual(len(r["record_sha256"]),64)
        self.assertFalse(r["authority"] or r["dispatch"])
        self.held(use(self.s,self.p))
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_CONSUMED")

    def test_revoke_before(self):
        self.assertEqual(f.revoke(self.s,self.p)["state"],"REVOKED_READY")
        self.held(use(self.s,self.p))
        self.held(f.revoke(self.s,self.p))
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_READY_REVOKED")

    def test_revoke_after(self):
        use(self.s,self.p)
        self.assertEqual(f.revoke(self.s,self.p)["state"],"REVOKED_CONSUMED")
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_CONSUMED_REVOKED")
        self.held(use(self.s,self.p))

    def test_bound_fields(self):
        for name in vars(self.p):
            v = getattr(self.p,name)
            for value in (None,True,digest("changed") if type(v) is bytes else v+1):
                with self.subTest(field=name,value=value):
                    self.held(use(self.s,replace(self.p,**{name:value})))
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_READY")

    def test_original(self):
        for raw in (None,b"",b"other",bytearray(ORIGINAL)):
            self.held(f.consume(self.s,self.p,raw,lambda:12))
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_READY")

    def test_expires(self):
        self.held(use(self.s,self.p,20))
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_PENDING")
        self.held(use(self.s,self.p))

    def test_too_early(self):
        self.held(use(self.s,self.p,9))

    def test_uncertain(self):
        def interrupted():
            raise RuntimeError
        self.held(f.consume(self.s,self.p,ORIGINAL,interrupted))
        self.held(use(self.s,self.p))
        self.assertEqual(f.revoke(self.s,self.p)["state"],"REVOKED_PENDING")

    def test_missing_store(self):
        self.held(use(replace(self.s,path=self.s.path+".absent"),self.p))
        self.assertFalse(Path(self.s.path+".absent").exists())
        self.held(use(replace(self.s,inode=self.s.inode+1),self.p))

    def test_process_interrupted(self):
        child = mp.get_context().Process(target=stop_at_pending,args=(self.s,self.p))
        child.start()
        child.join(12)
        self.assertEqual(child.exitcode,17)
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_PENDING")
        self.held(use(self.s,self.p))
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_PENDING")

    def test_lost_ack(self):
        ctx = mp.get_context()
        child = ctx.Process(target=lost_ack,args=(self.s,self.p))
        child.start()
        child.join(12)
        self.assertEqual(child.exitcode,0)
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_CONSUMED")
        self.held(use(self.s,self.p))

    def test_process_race(self):
        ctx = mp.get_context()
        go = ctx.Event()
        links = [ctx.Pipe(False) for _ in range(4)]
        children = [ctx.Process(target=worker,args=(self.s,self.p,go,w)) for _,w in links]
        for c in children:
            c.start()
        go.set()
        for c in children:
            c.join(12)
            self.assertEqual(c.exitcode,0)
        rows = [r.recv() for r,_ in links]
        for r,w in links:
            r.close()
            w.close()
        self.assertEqual(sum(r["state"]=="CONSUMED_RECORD_ONLY" for r in rows),1)
        self.assertEqual(f.reconcile(self.s,self.p)["state"],"HOLD_CONSUMED")
        self.held(use(self.s,self.p))


if __name__ == "__main__":
    unittest.main()
