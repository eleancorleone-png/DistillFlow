import unittest
from pr44_catalog import evidence_index, catalog, PINS

class IndexTests(unittest.TestCase):
    scope="a"*64

    def setUp(self):
        kinds=evidence_index(self.scope,[])["missing"]
        self.rows=[dict(scope=self.scope,kind=k,receipt_sha256=str(i)*64)
                   for i,k in enumerate(kinds,1)]

    def test_no_release(self):
        for n in range(6):
            result=evidence_index(self.scope,self.rows[:n])
            self.assertEqual(len(result["missing"]),5-n)
            self.assertEqual(result["status"],"HOLD")
            for f in ("verified","dispatch_allowed","cleanup_allowed","acceptance","provider_bound"):
                self.assertIs(result[f],False)

    def test_bad_records(self):
        for delta in [dict(scope="b"*64),dict(kind="cancel_requested"),dict(kind="pending"),
                      dict(receipt_sha256="0"*64),dict(extra="unexpected")]:
            with self.assertRaises(ValueError):
                evidence_index(self.scope,[dict(self.rows[0],**delta)])
        with self.assertRaises(ValueError):
            evidence_index(self.scope,[self.rows[0],dict(self.rows[1],receipt_sha256="1"*64)])

    def test_sources(self):
        for bad in ({},{p:b"x" for p in PINS}):
            with self.assertRaises(ValueError):
                catalog(bad)

