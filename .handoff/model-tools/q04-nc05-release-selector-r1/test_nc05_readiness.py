"""Run with python -B -m unittest test_nc05_readiness; add df-aem-001/r1
and the selector directory on a trusted import path. Synthetic inputs only.
"""
from hashlib import sha256
import unittest
from dataclasses import replace
from nc05_readiness import Binding, FIELDS, FIXED, SCHEMA, inspect_readiness
from nc05_release import canonical


P = tuple(sha256(n.encode()).hexdigest() for n in FIELDS)
T = (1, 4, 5)


def row(stage, extra, delta=None, transform=None):
    obj = {"schema": SCHEMA, "stage": stage, "pins": dict(zip(FIELDS, P)), **extra}
    obj.update(delta or {})
    raw = canonical(obj)
    if transform:
        raw = transform(raw)
    b = Binding(FIXED["operation"], obj["pins"]["attempt"], stage,
                "observer" if stage == "W.arm" else "custodian",
                "fixture-" + stage, sha256(raw).hexdigest(), len(raw), "original", "private")
    return b, replace(b), raw


def pair(k=None, w=None, transform=None):
    a = row("K.ready", {"mode":"protected_slot_held", "tick":2}, k)
    b = row("W.arm", {"mode":"read_only_prearmed", "tick":3,
                      "custody_sha256":a[0].sha256}, w, transform)
    return a,b


class Readiness(unittest.TestCase):
    def deny(self, k, w, pins=P, window=T):
        self.assertEqual(inspect_readiness(pins, window, k, w), "HOLD_INPUT")

    def test_pair_never_enables(self):
        self.assertEqual(inspect_readiness(P,T,*pair()), "HOLD_PAIR_MATCH_ONLY")

    def test_order_and_omission(self):
        a,b = pair()
        for x,y in ((a,None),(None,b),(b,a),(a,a),(b,b)):
            self.deny(x,y)

    def test_bytes_and_source(self):
        a,b = pair()
        self.deny(a,(b[0], b[1], b[2]+b" "))
        self.deny((a[0], replace(a[1],source="other"), a[2]),b)
        for d in (dict(task="other"),dict(role="issuer"),dict(access="public"),
                  dict(kind="derived"),dict(attempt="other")):
            self.deny(a,(replace(b[0],**d),replace(b[1],**d),b[2]))

    def test_each_pin(self):
        for name in FIELDS:
            delta = {"pins":dict(zip(FIELDS,P)) | {name:"f"*64}}
            with self.subTest(name=name):
                self.deny(*pair(w=delta))
                self.deny(*pair(k=delta))
        self.deny(*pair(),pins=list(P))
        self.deny(*pair(),pins=P[:-1]+("0"*64,))

    def test_shared_identity_even_when_all_agree(self):
        d = dict(zip(FIELDS,P))
        d["observer"] = d["executor"]
        self.deny(*pair(k={"pins":d},w={"pins":d}),pins=tuple(d.values()))

    def test_clock(self):
        for t in ((1,3,3),(3,4,5),(1,2,4),(1,True,5),(1,4,2**63)):
            self.deny(*pair(),window=t)
        for tick in (2,1,True,3.0):
            self.deny(*pair(w={"tick":tick}))

    def test_malformed_bound_bytes(self):
        for fn in (lambda r:b"\xff", lambda r:r+b" "*4096,
                   lambda r:r.replace(b'"tick":3',b'"tick":3,"tick":3')):
            self.deny(*pair(transform=fn))

    def test_scope_and_prehistory(self):
        self.deny(*pair(k={"mode":"released"}))
        for d in ({"mode":"writable"},{"schema":"other"},{"stage":"W.observe"},
                  {"custody_sha256":"f"*64},{"authorize":True}):
            self.deny(*pair(w=d))
