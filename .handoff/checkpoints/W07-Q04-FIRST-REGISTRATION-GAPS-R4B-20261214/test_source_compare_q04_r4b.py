import copy, hashlib, json, unittest
import preparation as p
import source_compare_q04_r4b as c

def digest(s):
    return hashlib.sha256(s.encode("ascii")).hexdigest()

def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

def pack(base, bodies, bind=True):
    if bind:
        for name, body in bodies.items():
            h = base["history"]
            ref = p.identity(body)
            context = p.identity(dict(scope_binding=p.identity(base["scope"]),
                                      attempt_ref=h["attempt_ref"], state=h["state"]))
            h["readbacks"][name] = {"reference":ref,
                "binding":p.identity(dict(context=context, obligation=name, reference=ref))}
    return canon(base), {name:canon(body) for name, body in bodies.items()}

def fixture(terminal):
    scope = {k:digest(k) for k in p.SCOPE}
    common = {k:digest(k) for k in c.SHARED}
    common["scope_binding_ref"] = p.identity(scope)
    name = "authority_terminal" if terminal else "authority_no_prior_scope"
    bodies = {n:{**common, "obligation":n, **{k:digest(k) for k in c.FIELDS[n]}}
              for n in ("outer_intake", "latest_head", "revocation_head", name)}
    bodies["outer_intake"].update(attempt_count=int(terminal), unresolved_count=0)
    bodies["latest_head"]["generation"] = 1
    if not terminal:
        bodies[name]["effect_count"] = 0
    base = {"origin":"synthetic_only", "schema":"Q04.OFFLINE.PREPARATION.R1", "scope":scope,
            "history":{"state":"TERMINAL_REFERENCE_ONLY" if terminal else "NO_PRIOR_REFERENCE_ONLY",
                       "attempt_ref":digest("attempt_ref") if terminal else None, "readbacks":{}},
            "reviews":dict.fromkeys(p.REVIEWS), "enrollment":dict.fromkeys(p.STAGE),
            "providers":dict.fromkeys(p.PORTS)}
    return base, common, bodies

MATCH = "HOLD_SYNTHETIC_HISTORY_PROJECTIONS_MATCH_ONLY"
class SourceCases(unittest.TestCase):
    def compare(self, base, expected, payloads, bind=True):
        packet, raw = pack(base, payloads, bind)
        o = c.compare(packet, expected, raw)
        self.assertEqual(o["decision"], "HOLD")
        self.assertEqual(o["live_verified"], 0)
        for k in ("permits_registration","permits_provider_binding","permits_link","permits_execution","retry"):
            self.assertIs(o[k],False)
        return o["reason"]
    def test_match_routes_hold_and_leave_other_gaps(self):
        for mode in (True, False):
            with self.subTest(mode=mode):
                self.assertEqual(self.compare(*fixture(mode)), MATCH)
    def test_expected_cut_is_external(self):
        b,x,v=fixture(True)
        x["challenge_ref"]=digest("different-externally-pinned")
        self.assertEqual(self.compare(b,x,v),"HOLD_PROJECTION_SHAPE_OR_CUT")
    def test_same_structure_does_not_rebind_changed_projection(self):
        b,x,v=fixture(False); pack(b,v)
        v["revocation_head"]["revocation_proof_ref"]=digest("different")
        self.assertEqual(self.compare(b,x,v,False),"HOLD_PROJECTION_DIGEST")
    def test_noncanonical_original_not_the_same_bytes(self):
        b,x,v=fixture(True);raw,y=pack(b,v)
        y["latest_head"]+=b" "
        self.assertEqual(c.compare(raw,x,y)["reason"],"HOLD_PROJECTION_DIGEST")
    def test_coverage_and_counters(self):
        b,x,v=fixture(True)
        v["outer_intake"]["unresolved_count"]=1
        self.assertEqual(self.compare(b,x,v),"HOLD_COVERAGE")
        v["outer_intake"]["unresolved_count"]=False
        self.assertEqual(self.compare(b,x,v),"HOLD_PROJECTION_FIELDS")
    def test_terminal_same_attempt_distinct_sources(self):
        b,x,v=fixture(True)
        t=v["authority_terminal"]
        t["attempt_ref"]=digest("wrong")
        self.assertEqual(self.compare(b,x,v),"HOLD_TERMINAL_BINDING")
        t["attempt_ref"]=digest("attempt_ref")
        t["observer_readback_ref"]=t["custody_seal_ref"]
        self.assertEqual(self.compare(b,x,v),"HOLD_TERMINAL_BINDING")
    def test_absence_not_no_effect_or_unknown(self):
        b,x,v=fixture(False)
        v["outer_intake"]["attempt_count"]=1
        self.assertEqual(self.compare(b,x,v),"HOLD_ABSENCE_BINDING")
        b["history"].update(state="UNKNOWN",readbacks=None)
        self.assertEqual(c.compare(canon(b),x,{})["reason"],"HOLD_ORIGINAL_READBACK_ONLY")
    def test_never_process_actual_origin(self):
        b,x,v=fixture(True); b["origin"]="native"
        self.assertEqual(self.compare(b,x,v),"HOLD_PACKET_NOT_COMPARABLE")
