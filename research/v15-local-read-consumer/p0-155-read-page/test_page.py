"""P155 local synthetic API and no-effect checks; no provider calls."""
import hashlib,json,tempfile,unittest
from pathlib import Path
import workspace_adapter as A
import orchestrator as O
class T(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.raw=b''.join(f"line{i}\n".encode() for i in range(1,251));(self.root/"storage.py").write_bytes(self.raw);(self.root/"v16.py").write_bytes(b"x\ny\n")
  self.a=A.Adapter(self.root,{"storage.py":"read_only","v16.py":"replace","notes.md":"new"})
 def tearDown(self):self.a.close();self.temp.cleanup()
 def call(self,op,**kw):
  return json.loads(self.a.batch(A.encode([dict(op=op,**kw)])))[0]
 def eng(self,name,args,id="a"):
  x=dict(id=id,type="function",function=dict(name=name,arguments=O.c(args).decode()))
  engine=object.__new__(O.Engine);engine.adapter=A
  return engine._tools("BASELINE",self.a,[x])
 def test_exact_page_and_eof(self):
  r=self.call("read_page",name="storage.py",start=1,limit=200)
  self.assertEqual((r["line_count"],r["actual_end"],r["next_start"],r["eof"]),(250,200,201,False))
  t=self.call("read_page",name="storage.py",start=201,limit=200)
  self.assertEqual((t["actual_end"],t["next_start"],t["eof"]),(250,None,True))
  self.assertEqual(t["lines"][0],[201,"line201"]);self.assertEqual(t["sha256"],A.sha(self.raw))
 def test_empty_and_beyond(self):
  for start,status in [(251,"READ_PAGE"),(252,"READ_PAGE_OUT_OF_RANGE")]:
   r=self.call("read_page",name="storage.py",start=start,limit=4)
   self.assertEqual(r["status"],status);self.assertEqual(r["lines"],[]);self.assertTrue(r["eof"])
  self.assertEqual(A.read_page(b"",1,10)["lines"],[])
 def test_wrong_type_and_limits(self):
  for start,limit in [(True,1),(0,1),(1,True),(1,201),(1,0)]:
   with self.assertRaises(A.Hold):self.call("read_page",name="storage.py",start=start,limit=limit)
 def test_legacy_read_stays_exact(self):
  with self.assertRaises(A.Hold):self.call("lines",name="storage.py",start=240,end=999)
  r=self.eng("workspace_batch",dict(calls=[dict(op="lines",name="storage.py",start=240,end=999)]))
  self.assertEqual(r[0]["reason"],"LEGACY_LINE_RANGE")
  self.assertEqual(self.call("lines",name="storage.py",start=240,end=250)["lines"][-1],[250,"line250"])
 def test_long_line_no_truncation(self):
  r=A.read_page(b"\x01"*20000+b"\n",1,1)
  self.assertEqual(r["status"],"READ_PAGE_LINE_TOO_LARGE");self.assertEqual(r["lines"],[]);self.assertIsNone(r["next_start"])
 def test_flat_read_only_and_absent(self):
  before=self.a._snapshot()
  r=self.eng("read_page",dict(name="v16.py",start=1,limit=2))
  self.assertEqual(r[0][0]["lines"],[[1,"x"],[2,"y"]])
  no=self.eng("read_page",dict(name="notes.md",start=1,limit=2))
  self.assertEqual(no[0]["reason"],"READ_SLOT_ABSENT")
  self.assertEqual(self.a._snapshot(),before)
 def test_mutation_strict_and_hint(self):
  before=self.a._snapshot();args=dict(name="v16.py",old_sha256=A.sha(before["v16.py"]),start=1,end=1,text="z")
  r=self.eng("replace_lines",args)
  self.assertEqual(r[0]["reason"],"REPLACEMENT_REQUIRES_FINAL_NEWLINE")
  self.assertEqual(self.a._snapshot(),before)
  args["text"]="z\n";ok=self.eng("replace_lines",args)
  self.assertEqual(ok[0][0]["status"],"REPLACED");self.assertEqual(self.a._snapshot()["v16.py"],b"z\ny\n")
 def test_no_stale_read_or_cross_slot_mutation(self):
  before=self.a._snapshot()
  for n in ("storage.py","../v16.py"):
   r=self.eng("replace_lines",dict(name=n,old_sha256="0"*64,start=1,end=1,text="z\n"))
   self.assertEqual(r[0]["status"],"INVALID_NO_EFFECT")
  self.assertEqual(self.a._snapshot(),before)
 def test_mixed_flat_read_write_denied(self):
  before=self.a._snapshot();e=object.__new__(O.Engine);e.adapter=A
  def tc(name,args,id):return dict(id=id,type="function",function=dict(name=name,arguments=O.c(args).decode()))
  calls=[tc("read_page",dict(name="v16.py",start=1,limit=2),"1"),tc("replace_lines",dict(name="v16.py",old_sha256=A.sha(before["v16.py"]),start=1,end=1,text="z\n"),"2")]
  self.assertTrue(all(x["status"]=="INVALID_NO_EFFECT" for x in e._tools("BASELINE",self.a,calls)))
  self.assertEqual(self.a._snapshot(),before)
if __name__=="__main__":unittest.main(verbosity=2)
