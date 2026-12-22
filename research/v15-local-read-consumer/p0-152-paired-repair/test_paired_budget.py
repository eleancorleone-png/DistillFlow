"""Synthetic-only P152 per-lane budget controls, not a model run."""
import hashlib,tempfile,unittest
from pathlib import Path
from rolling_ledger import Ledger,RESERVE,MAX_INPUT,MAX_OUTPUT,Hold,audit
def h(x):return hashlib.sha256(str(x).encode()).hexdigest()
def receipt(hit=0,miss=MAX_INPUT,out=MAX_OUTPUT):
    return dict(model="deepseek-flash",fingerprint="dummy",response_sha=h(("response",hit,miss,out)),usage=dict(prompt_tokens=hit+miss,prompt_cache_hit_tokens=hit,prompt_cache_miss_tokens=miss,completion_tokens=out,total_tokens=hit+miss+out))
class Test(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.p=Path(self.dir.name)/"ledger"
        self.l=Ledger.create(self.p,2*RESERVE+2000,h("one occurrence"),clock=lambda:0)
    def tearDown(self):
        self.l.close();self.dir.cleanup()
    def test_one_lane_cannot_use_other_reservation(self):
        i=self.l.admit('BASELINE',1,h('a'))
        self.assertEqual(self.l.complete(i,receipt()),RESERVE)
        # Global has enough for another reservation, but that lane does not.
        with self.assertRaises(Hold):self.l.admit('BASELINE',1,h('b'))
        j=self.l.admit('TREATMENT',1,h('c'))
        self.assertEqual(self.l.complete(j,receipt()),RESERVE)
        self.assertEqual(audit(self.p)['attempts'],2)
    def test_symmetric(self):
        i=self.l.admit('TREATMENT',1,h('A'));self.l.complete(i,receipt())
        with self.assertRaises(Hold):self.l.admit('TREATMENT',1,h('B'))
        j=self.l.admit('BASELINE',1,h('C'));self.l.complete(j,receipt())
        self.assertEqual(audit(self.p)['known_peak_estimate_units'],2*RESERVE)
    def test_unknown_global_stop(self):
        i=self.l.admit('BASELINE',1,h('A'));self.l.unknown(i)
        with self.assertRaises(Hold):self.l.admit('TREATMENT',1,h('B'))
        self.assertEqual(audit(self.p)['unknown_or_pending'],1)
        self.assertEqual(audit(self.p)['conservative_obligation_units'],RESERVE)
    def test_usage_small_separate(self):
        for lane in ('BASELINE','TREATMENT'):
            for i in range(2):
                row=self.l.admit(lane,1,h((lane,i)));self.l.complete(row,receipt(miss=1,out=1))
        with self.assertRaises(Hold):self.l.admit('TREATMENT',1,h('too much'))
        self.assertEqual(audit(self.p)['known_peak_estimate_units'],4000)
if __name__=='__main__':unittest.main(verbosity=2)
