"""Synthetic projection controls. Run with python -I -B test_q04_attempt_join.py."""
from pathlib import Path
import runpy
import unittest

m = runpy.run_path(str(Path(__file__).with_name("q04_attempt_join.py")))
join = m["compare_future"]
sha = lambda s: m["digest"](s.encode())


def fixture():
    pin = {k:sha(k) for k in m["COMMON"]}
    pin.update(source=m["EMITTER"], attempt=sha("new")[:32], commit=sha("commit")[:40])
    data = dict(pin, count=33, sha256=m["frame"](pin["attempt"]))
    e = dict(data, actor=pin["e_role"], consume=sha("spent"), eof=True, exit_code=0)
    k = dict(data, actor=pin["k_role"], consume=sha("spent"), file=sha("file"), seal_id=sha("seal"))
    w = dict(data, actor=pin["w_role"], before=k["file"], after=k["file"], seal_id=k["seal_id"],
             lease=sha("lease"), confirmation=sha("lease"), eof=True)
    return pin, e, k, w


class Controls(unittest.TestCase):
    def test_join_does_not_grant(self):
        self.assertEqual(join(*fixture()), "MATCH_PROJECTION_ONLY")

    def test_untrusted_receipts(self):
        check = m["check_archived_pair"]
        self.assertEqual(check([])["status"], "HOLD_UNKNOWN")
        self.assertEqual(check([b"{}",b"{}"])["status"], "HOLD_INPUT_PIN")

    def test_unknown(self):
        self.assertEqual(join(None,None,None,None), "HOLD_UNKNOWN")

    def test_prior_attempt(self):
        a = fixture()
        a[0]["attempt"] = "4ec8acc5ffa24bcc8915cfa38260b3c0"
        self.assertEqual(join(*a), "HOLD_ARCHIVED_ATTEMPT")

    def test_shared_role(self):
        a = fixture()
        for r in a:
            r["w_role"] = r["k_role"]
        self.assertEqual(join(*a), "HOLD_REGISTRY")

    def test_missing_seal_or_extra_claim(self):
        a = fixture()
        self.assertEqual(join(a[0],a[1],None,a[3]), "HOLD_UNKNOWN")
        a[3]["accepted"] = True
        self.assertEqual(join(*a), "HOLD_UNKNOWN")


def mutate(index, key, value, expected):
    def trial(self):
        a = fixture()
        a[index][key] = value
        self.assertEqual(join(*a), "HOLD_"+expected)
    return trial


for ix in (1,2,3):
    for field in sorted(m["COMMON"]):
        setattr(Controls,f"test_drift_{ix}_{field}", mutate(ix,field,sha("wrong")[:len(fixture()[0][field])],
                                                          "CROSS_ATTEMPT_OR_ORIGIN"))
    for field, value, reason in [("count",34,"FRAME"), ("sha256",sha("other"),"FRAME"),
                                 ("actor",sha("wrong"),"ROLE")]:
        setattr(Controls,f"test_{ix}_{field}",mutate(ix,field,value,reason))
for ix, field in [(1,"consume"),(2,"seal_id"),(2,"file"),(3,"before"),(3,"after"),(3,"lease"),(3,"confirmation")]:
    setattr(Controls,f"test_{ix}_{field}",mutate(ix,field,sha("other"),"OBJECT_OR_RECEIPT"))
for ix, field, value in [(1,"exit_code",False),(1,"eof",1),(3,"eof",False)]:
    setattr(Controls,f"test_{ix}_{field}",mutate(ix,field,value,"TERMINAL"))

if __name__ == "__main__":
    unittest.main()
