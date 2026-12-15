import tempfile
import unittest
import sqlite3
from contextlib import closing
from pathlib import Path
from hashlib import sha256

from distillflow.turn_reuse import Hold, Request, Scope, Source, TurnStore


class TurnReuseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "ranges.db"
        self.values = {"p": b"abcdefghij", "q": b"1234567890"}
        self.calls = []
        self.scope = Scope("project", "task", "recipient", "grant-1")

    def read(self, requests, scope=None, authority=lambda *args: True):
        versions = {name: Source(sha256(body).hexdigest(), len(body))
                    for name, body in self.values.items()}
        def load(name, version, start, end):
            self.calls.append((name,start,end))
            return self.values[name][start:end]
        return TurnStore(self.db).read(scope or self.scope, versions, requests,
                                       authorize=authority, load=load)

    def test_restart_partial_and_covered(self):
        self.read([Request("p",2,5)])
        self.calls.clear()
        first, second = self.read([Request("p",0,8),Request("p",3,6)])
        self.assertEqual(self.calls,[("p",0,2),("p",5,8)])
        self.assertEqual((first.data,first.reused_bytes,first.loaded_bytes),
                         (b"abcdefgh",3,5))
        self.assertEqual((second.data,second.reused_bytes,second.loaded_bytes),
                         (b"def",3,0))
        self.calls.clear()
        self.assertEqual(self.read([Request("p",1,7)])[0].data,b"bcdefg")
        self.assertEqual(self.calls,[])

    def test_scope_and_same_size_source_change(self):
        request = [Request("p",0,3)]
        self.read(request)
        for scope in (Scope("project","other","recipient","grant-1"),
                      Scope("project","task","other","grant-1"),
                      Scope("project","task","recipient","grant-2")):
            self.assertEqual(self.read(request,scope)[0].reused_bytes,0)
        self.values["p"] = b"zbcdefghij"
        self.assertEqual(self.read(request)[0].data,b"zbc")
        self.assertEqual(self.calls.count(("p",0,3)),5)

    def test_all_requests_validate_before_any_read(self):
        for requests in ([Request("p",0,3), Request("missing",0,1)],
                         [Request("p",0,3), Request("q",1,999)]):
            with self.assertRaises(Hold):
                self.read(requests)
            self.assertEqual(self.calls,[])

    def test_revoked_during_acquisition_rollback(self):
        planned = iter((True,False))
        with self.assertRaises(Hold):
            self.read([Request("p",0,3)],authority=lambda *args: next(planned))
        self.assertEqual(self.read([Request("p",0,3)])[0].reused_bytes,0)
        self.calls.clear()
        with self.assertRaises(Hold):
            self.read([Request("p",0,3)],authority=lambda *args: False)
        self.assertEqual(self.calls,[])

    def test_same_length_store_corruption_denied(self):
        self.read([Request("p",0,3)])
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE ranges SET content=?",(b"xyz",))
        self.calls.clear()
        with self.assertRaisesRegex(Hold,"HOLD_CORRUPT_RANGE"):
            self.read([Request("p",0,3)])
        self.assertEqual(self.calls,[])


if __name__ == "__main__":
    unittest.main()
