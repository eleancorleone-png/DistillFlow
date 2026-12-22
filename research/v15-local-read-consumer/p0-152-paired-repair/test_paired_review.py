import json,tempfile,unittest,sys,sqlite3
from pathlib import Path
import orchestrator as O, entry
from paired_review import review
from recover_audit import verify
HOST=Path(__file__).parent/"host"
A=O.load_pinned("workspace_adapter",HOST/"workspace_adapter.py")
L=O.load_pinned("rolling_ledger",HOST/"rolling_ledger.py")
NAV=O.load_pinned("portable_navigation",HOST/"nav/adapter.py")
(HOST/"nav/installed").chmod(0o700)
NAV.verify()
TRIGGER="f"*40;RUN=1500002
class Cases(unittest.TestCase):
 def test_new_synthetic_audit_and_blind_grade_admission(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);occ=O.sha((TRIGGER+":"+str(RUN)).encode());l=L.Ledger.create(root/"ledger",100*L.U,occ)
   initial={n:(HOST/"fixture"/n).read_bytes() for n in O.READ}
   def runner(*_):
    return O.c(dict(status="FAIL",exit_code=1,stdout="synthetic only",stderr="",elapsed_ms=1,truncated=False,cleanup_verified=True,diagnostic={}))
   engine=O.Engine(root/"engine",initial,(HOST/"fixture/contract.md").read_bytes(),A,l,entry.Dummy(O),runner,NAV.navigate)
   try:summary=engine.run()
   finally:l.close()
   (root/"report.json").write_bytes(O.c(dict(schema="DF-LONG-OBSERVATION/1",mode="dummy",summary=summary,ledger=L.audit(root/"ledger"),nav=NAV.metrics(),trigger=TRIGGER)))
   r=review(root,HOST.parent/"fixture.zip",TRIGGER,RUN,verify,mode="dummy")
   self.assertEqual(r["attempts"],11)
   self.assertEqual(r["nav_model_calls"],1)
   self.assertEqual(r["nav_output_delivered_next_request"],1)
   self.assertEqual(r["nav_frozen_source_selected_excerpt_delivered"],1)
   self.assertFalse(r["provider_dispatch_proven"])
   self.assertEqual(r["final_candidates"]["BASELINE"]["missing"],["v16.py"])
   self.assertEqual(r["final_candidates"]["TREATMENT"]["missing"],["v16.py","v16_cli.py"])
   with self.assertRaises(RuntimeError):review(root,HOST.parent/"fixture.zip",TRIGGER,RUN+1,verify,mode="dummy")
if __name__=="__main__":unittest.main(verbosity=2)
