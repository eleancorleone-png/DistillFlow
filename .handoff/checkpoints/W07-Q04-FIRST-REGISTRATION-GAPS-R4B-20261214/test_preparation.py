import copy
import hashlib
import json
import subprocess
import sys
import unittest
import preparation as p

def r(x):return hashlib.sha256(x.encode()).hexdigest()
def group(keys, bind, prefix):
    return {k:dict(reference=r(prefix+k),binding=p.identity(dict(context=bind,obligation=k,reference=r(prefix+k)))) for k in keys}

def fixture(terminal=True):
    scope={k:r(k) for k in p.SCOPE}; bind=p.identity(scope)
    a=r("attempt") if terminal else None
    status="TERMINAL_REFERENCE_ONLY" if terminal else "NO_PRIOR_REFERENCE_ONLY"
    hb=p.identity(dict(scope_binding=bind, attempt_ref=a,state=status))
    return dict(schema="Q04.OFFLINE.PREPARATION.R1",origin="synthetic_only",scope=scope,
      history=dict(state=status,readbacks=group(("outer_intake","latest_head","revocation_head","authority_terminal" if terminal else "authority_no_prior_scope"),hb,"H"),attempt_ref=a),
      reviews=group(p.REVIEWS,bind,"R"),enrollment=group(p.STAGE,bind,"E"),providers=group(p.PORTS,bind,"P"))

class Cases(unittest.TestCase):
    def hold(self,d,reason):
        out=p.inspect(d if isinstance(d,bytes) else json.dumps(d).encode())
        self.assertEqual(out["decision"],"HOLD")
        self.assertEqual(out["reason"],reason)
        self.assertEqual(out["live_verified"],0)
        self.assertFalse(any(out[k] for k in ("permits_registration","permits_provider_binding","permits_link","permits_execution","retry")))
    def test_complete_terminal_only_structure(self): self.hold(fixture(),"HOLD_SYNTHETIC_STRUCTURE_ONLY")
    def test_complete_no_prior_only_structure(self): self.hold(fixture(False),"HOLD_SYNTHETIC_STRUCTURE_ONLY")
    def test_never_import_live(self):
        x=fixture();x["origin"]="original_current_registry";self.hold(x,"HOLD_REAL_INPUT_ROUTE_NOT_SUPPORTED")
    def test_unknown(self):
        x=fixture();x["history"]["state"]="UNKNOWN";self.hold(x,"HOLD_ORIGINAL_READBACK_ONLY")
    def test_missing_outer(self):
        x=fixture();x["history"]["readbacks"]["outer_intake"]=None;self.hold(x,"HOLD_HISTORY_REFERENCES_MISSING")
    def test_missing_head(self):
        x=fixture(False);x["history"]["readbacks"]["latest_head"]=None;self.hold(x,"HOLD_HISTORY_REFERENCES_MISSING")
    def test_missing_revocation_head(self):
        x=fixture();x["history"]["readbacks"]["revocation_head"]=None;self.hold(x,"HOLD_HISTORY_REFERENCES_MISSING")
    def test_terminal_no_attempt(self):
        x=fixture();x["history"]["attempt_ref"]=None;self.hold(x,"HOLD_HISTORY_ATTEMPT")
    def test_terminal_changed_attempt(self):
        x=fixture();x["history"]["attempt_ref"]=r("other");self.hold(x,"HOLD_INVALID_PACKET")
    def test_old_boot(self):
        x=fixture();x["scope"]["boot_ref"]=r("old");self.hold(x,"HOLD_INVALID_PACKET")
    def test_history_claim_changed(self):
        x=fixture(False);x["history"]["state"]="TERMINAL_REFERENCE_ONLY";x["history"]["attempt_ref"]=r("fake");self.hold(x,"HOLD_INVALID_PACKET")
    def test_reject_path_in_reference(self):
        x=fixture();x["enrollment"][p.STAGE[0]]["reference"]="fake/role.json";self.hold(x,"HOLD_INVALID_PACKET")
    def test_zero_reference(self):
        x=fixture();x["providers"][p.PORTS[0]]["reference"]="0"*64;self.hold(x,"HOLD_INVALID_PACKET")
    def test_missing_enrollment(self):
        x=fixture();x["enrollment"][p.STAGE[0]]=None;self.hold(x,"HOLD_MISSING_REFERENCES")
    def test_missing_provider(self):
        x=fixture();x["providers"][p.PORTS[5]]=None;self.hold(x,"HOLD_MISSING_REFERENCES")
    def test_missing_review(self):
        x=fixture();x["reviews"][p.REVIEWS[1]]=None;self.hold(x,"HOLD_MISSING_REFERENCES")
    def test_echo_as_independent_reference_denied(self):
        x=fixture(); slot=p.PORTS[0]; ref=x["reviews"][p.REVIEWS[0]]["reference"]
        x["providers"][slot]=dict(reference=ref,binding=p.identity(dict(context=p.identity(x["scope"]),obligation=slot,reference=ref)))
        self.hold(x,"HOLD_EVIDENCE_ROLE_ALIAS")
    def test_role_slot_swapped(self):
        x=fixture(); a,b=p.STAGE[:2]
        x["enrollment"][a],x["enrollment"][b]=x["enrollment"][b],x["enrollment"][a]
        self.hold(x,"HOLD_INVALID_PACKET")
    def test_reference_value_swapped(self):
        x=fixture(); a,b=p.STAGE[:2]
        x["enrollment"][a]["reference"],x["enrollment"][b]["reference"]=x["enrollment"][b]["reference"],x["enrollment"][a]["reference"]
        self.hold(x,"HOLD_INVALID_PACKET")
    def test_duplicate_key(self): self.hold(b'{"schema":1,"schema":2}',"HOLD_INVALID_PACKET")
    def test_oversized_packet(self): self.hold(b"x"*(p.SIZE+1),"HOLD_INPUT")
    def test_cli_has_hold_exit_even_when_complete(self):
        r=subprocess.run([sys.executable,"-B","preparation.py"],input=json.dumps(fixture()).encode(),capture_output=True,check=False)
        self.assertEqual(r.returncode,79);self.assertFalse(json.loads(r.stdout)["permits_execution"])

if __name__=="__main__":unittest.main(verbosity=2)
