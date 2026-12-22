import itertools,unittest,random
from planner import *
def brute(sources,required):
    src={n:(b,visible(b)) for n,b in sources.items()}
    # Exhaustively choose every partition of each sorted required list.
    options=[]
    for n in sorted(required):
        p=sorted(required[n]);plans=[]
        for mask in range(1<<(len(p)-1)):
            a=0;plan=[]
            for j in range(len(p)-1):
                if mask>>j&1:
                    plan.append(call(n,p[a],p[j]));a=j+1
            plan.append(call(n,p[a],p[-1]))
            if all(x["end"]-x["start"]<MAX_LINES for x in plan):plans.append(plan)
        options.append(plans)
    vals=[]
    for q in itertools.product(*options):
        plan=[x for p in q for x in p];m=measure(plan,src,required);vals.append((m["total_bytes"],m["calls"]))
    return min(vals)
class Cases(unittest.TestCase):
 def equal(self,src,req):
    r=solve(src,req);self.assertEqual((r["total_bytes"],r["calls"]),brute(src,req))
 def test_exhaustive_all_small_sets(self):
    lines=["a","x"*100,"\\quote\"","汉字🙂","z","p"*80]
    s={"a.py":"\n".join(lines).encode()}
    for mask in range(1,1<<len(lines)):
      self.equal(s,{"a.py":{i+1 for i in range(len(lines)) if mask>>i&1}})
 def test_two_files(self):
    s={"a.py":b"a\nx\ny\nz\n","b.py":"甲\n\"\n\\\n丁".encode()}
    for i,j in itertools.product(range(1,16),repeat=2):
     self.equal(s,{"a.py":{k+1 for k in range(4) if i>>k&1},"b.py":{k+1 for k in range(4) if j>>k&1}})
 def test_200_201(self):
    s={"a.py":b"\n"*201}
    self.equal(s,{"a.py":{1,200}});self.equal(s,{"a.py":{1,201}})
    self.assertEqual(solve(s,{"a.py":{1,201}})["calls"],2)
 def test_eight_nine_boundary(self):
    # Large literal gaps force nine distinct intervals (one per file), exactly two batches.
    s={f"f{i}.py":b"x\n" for i in range(9)}
    self.equal(s,{n:{1} for n in s})
    r=solve(s,{n:{1} for n in s});self.assertEqual(r["batches"],2)
 def test_escape_and_line_number(self):
    b=("x\n"*9+"\"\\汉🙂\n"+"\t\x01\n"+"尾").encode()
    self.equal({"a.py":b},{"a.py":{9,10,12}})
 def test_response_budget_unsupported_not_unsat(self):
    with self.assertRaisesRegex(ValueError,"HOLD_BUDGET_PROFILE_UNSUPPORTED"):
      solve({"a.py":b"\x01"*30000+b"\n"},{"a.py":{1}})
 def test_bad_range_or_bool(self):
    for req in ({2},{True}):
     with self.assertRaises(ValueError):solve({"a.py":b"x"},{"a.py":req})
 def test_adapter_name_closed(self):
    for n in ("README","../a.py","x.txt"):
     with self.assertRaisesRegex(ValueError,"HOLD_NAME"):solve({n:b"x"},{n:{1}})
 def test_coverage_verifier(self):
    with self.assertRaisesRegex(ValueError,"HOLD_COVERAGE"):
     measure([call("a.py",1,1)],{"a.py":(b"a\nb",["a","b"])},{"a.py":{1,2}})
if __name__=="__main__":unittest.main(verbosity=2)
