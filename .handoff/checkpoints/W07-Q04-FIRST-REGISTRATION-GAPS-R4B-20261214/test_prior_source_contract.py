"""Synthetic source-contract vectors only. No real selector, database or authorization."""
import json
from pathlib import Path
import unittest
import preparation as p
from test_preparation import fixture, r

C = json.loads(Path(__file__).with_name("prior_source_contract.json").read_text(encoding="utf8"))

def frame(terminal):
    packet = fixture(terminal)
    hist = packet["history"]
    common = {k:r(k) for k in C["shared"]}
    common["scope_binding_ref"] = p.identity(packet["scope"])
    bodies = {name:dict(common, obligation=name, **{k:r(k) for k in C["fields"][name]})
              for name in hist["readbacks"]}
    bodies["outer_intake"].update(attempt_count=int(terminal), unresolved_count=0)
    bodies["latest_head"]["generation"] = 1
    if terminal:
        bodies["authority_terminal"]["attempt_ref"] = hist["attempt_ref"]
    else:
        bodies["authority_no_prior_scope"]["effect_count"] = 0
    return packet, common, bodies

def linked(packet, common, bodies):
    """Exercise source joins absent from the reference-only R4b packet; not trust verification."""
    h = packet["history"]
    if set(bodies) != set(h["readbacks"]) or common["scope_binding_ref"] != p.identity(packet["scope"]):
        return False
    for name, b in bodies.items():
        if not p.exact(b, ["obligation"] + C["shared"] + C["fields"][name]) or b["obligation"] != name:
            return False
        if any(b[k] != common[k] for k in C["shared"]):
            return False
        if any(not p.pin(v) if k.endswith("_ref") else type(v) is not int or v < 0
               for k,v in b.items() if k != "obligation"):
            return False
    o, l = bodies["outer_intake"], bodies["latest_head"]
    if o["unresolved_count"] or any(o[k] != l[k] for k in ("coverage_start_ref","coverage_end_ref","intake_root_ref")):
        return False
    if h["state"] == "NO_PRIOR_REFERENCE_ONLY":
        a = bodies["authority_no_prior_scope"]
        return h["attempt_ref"] is None and o["attempt_count"] == a["effect_count"] == 0 and a["intake_root_ref"] == o["intake_root_ref"]
    if h["state"] != "TERMINAL_REFERENCE_ONLY":
        return False
    a = bodies["authority_terminal"]
    return (o["attempt_count"] > 0 and a["attempt_ref"] == h["attempt_ref"] and
            a["intake_root_ref"] == o["intake_root_ref"] and
            len({a[k] for k in C["fields"]["authority_terminal"]}) == len(C["fields"]["authority_terminal"]))

class SourceVectors(unittest.TestCase):
    def test_both_reference_joins_still_hold(self):
        for terminal in (True, False):
            packet, common, bodies = frame(terminal)
            self.assertTrue(linked(packet,common,bodies))
            h = packet["history"]
            hb = p.identity(dict(scope_binding=common["scope_binding_ref"],attempt_ref=h["attempt_ref"],state=h["state"]))
            for name,b in bodies.items():
                ref = p.identity(b)
                h["readbacks"][name] = dict(reference=ref,binding=p.identity(dict(context=hb,obligation=name,reference=ref)))
            out = p.inspect(json.dumps(packet).encode())
            self.assertEqual((out["reason"],out["live_verified"]), ("HOLD_SYNTHETIC_STRUCTURE_ONLY",0))
    def test_unknown(self):
        packet, common, bodies = frame(False)
        packet["history"].update(state="UNKNOWN",readbacks=None)
        self.assertEqual(p.inspect(json.dumps(packet).encode())["reason"], "HOLD_ORIGINAL_READBACK_ONLY")
    def test_incomplete_cut_or_invalid_readback(self):
        for terminal,name,k,v in [
            (False,"outer_intake","attempt_count",1),(False,"outer_intake","attempt_count",False),
            (False,"authority_no_prior_scope","effect_count",1),(False,"latest_head","coverage_start_ref",r("late")),
            (True,"outer_intake","unresolved_count",1),(True,"authority_terminal","attempt_ref",r("other")),
            (True,"authority_terminal","os_terminal_ref",None),(True,"authority_terminal","observer_readback_ref",r("custody_seal_ref")),
            (True,"revocation_head","cut_ref",r("old")),(False,"latest_head","challenge_ref",r("stale"))]:
            packet, common, bodies = frame(terminal)
            bodies[name][k] = v
            self.assertFalse(linked(packet, common, bodies),k)
