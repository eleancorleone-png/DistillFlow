import hashlib
import json
import unittest
import intake

def witness(case):
    if case == "android":
        surface, session, observer, n, result = "android_app", "fixture-android-session", "fixture-observer-android", 7, 50
    else:
        surface, session, observer, n, result = "ordinary_web", "fixture-web-session", "fixture-observer-web", 13, 170
    binding = {"attempt_id": "fixture-attempt-" + case, "task_id": "fixture-task-" + case,
               "session_id": session, "surface": surface,
               "challenge": hashlib.sha256(("fixture-challenge-" + case).encode()).hexdigest()}
    payload = json.dumps({"binding": binding, "result": result}, sort_keys=True, separators=(",", ":")).encode()
    receipt = hashlib.sha256(payload).hexdigest()
    adapter = "fixture-adapter-log"
    defs = [
        ("start", observer, {"mode": "ordinary_chat"}),
        ("claim_synthetic_task", adapter, {"input": n}),
        ("run_fixed_test", adapter, {"input": n, "result": result}),
        ("submit_verifiable_receipt", adapter, {"result": result, "receipt_sha256": receipt}),
        ("terminal", observer, {"receipt_sha256": receipt}),
    ]
    events = [dict(d, kind=k, source=s, seq=i, binding=dict(binding)) for i,(k,s,d) in enumerate(defs,1)]
    return {"schema": "car-a-intake-fixture-v1", "mode": "synthetic_fixture", "events": events,
            "readback": {"source": "fixture-readback-log", "seq": 6, "rows":
                         [{"binding": dict(binding), "result": result, "receipt_sha256": receipt}]}}

class Fixtures(unittest.TestCase):
    def check(self, case, data, reason=None):
        raw = data if type(data) is bytes else json.dumps(data).encode()
        r = intake.assess(case, raw)
        for key in ("provenance_verified","live_acceptance","production_authorized"):
            self.assertIs(r[key], False)
        self.assertEqual(r.get("reason"), reason)
        self.assertEqual(r["status"], "NO_MATCH" if reason else "SYNTHETIC_MATCH")
    def test_android(self):
        self.check("android", witness("android"))
    def test_web(self):
        self.check("web", witness("web"))
    def test_nested_duplicate_even_escaped(self):
        raw=json.dumps(witness("web")).encode().replace(b'"surface": "ordinary_web"',b'"surface": "ordinary_web", "\\u0073urface": "ordinary_web"',1)
        self.check("web",raw,"DUPLICATE_KEY")
    def test_cross_surface(self):
        self.check("web",witness("android"),"WRONG_FIXTURE_SOURCE")
    def test_witnesses_are_distinct_roles(self):
        x=witness("web"); x["readback"]["source"]=x["events"][3]["source"]
        self.check("web",x,"WRONG_FIXTURE_SOURCE")
    def test_wrong_binding_fields(self):
        for k in ("attempt_id","challenge","session_id","surface","task_id"):
            x=witness("web"); x["events"][4]["binding"][k]="different"
            self.check("web",x,"WRONG_BINDING")
    def test_swapped_order(self):
        x=witness("web"); x["events"][1],x["events"][2]=x["events"][2],x["events"][1]
        self.check("web",x,"WRONG_TOOL_ORDER")
    def test_duplicate_or_unknown(self):
        for count,reason in ((0,"HOLD_UNKNOWN"),(2,"DUPLICATE_OR_AMBIGUOUS_ROW")):
            x=witness("web"); x["readback"]["rows"]*=count
            self.check("web",x,reason)
    def test_wrong_ui_action(self):
        x=witness("web"); x["events"].insert(1,{"kind":"permission_prompt"})
        self.check("web",x,"HOLD_UI_ACTION")
    def test_work_not_ordinary(self):
        x=witness("web"); x["events"][0]["mode"]="work"
        self.check("web",x,"WRONG_CHAT_MODE")
    def test_live_and_self_attested_not_accepted(self):
        x=witness("web"); x["mode"]="live"
        self.check("web",x,"FIXTURE_ONLY"); x["independentReadback"]=True
        self.check("web",x,"INVALID_SHAPE")
    def test_terminal_and_row_corruption(self):
        x=witness("web"); x["events"][4]["receipt_sha256"]="0"*64
        self.check("web",x,"RECEIPT_MISMATCH")
        x=witness("web"); x["readback"]["rows"][0]["result"]=171
        self.check("web",x,"READBACK_MISMATCH")
    def test_fixed_oracle_and_wrong_numeric_types(self):
        for value,reason in ((True,"FIXED_ORACLE_MISMATCH"),(169,"FIXED_ORACLE_MISMATCH"),
                             ("170","FIXED_ORACLE_MISMATCH"),(170.0,"NON_INTEGER_NUMBER")):
            x=witness("web"); x["events"][2]["result"]=value
            self.check("web",x,reason)
    def test_boolean_sequence(self):
        x=witness("web"); x["events"][0]["seq"]=True
        self.check("web",x,"WRONG_SEQUENCE")
    def test_untrusted_syntax(self):
        for raw,reason in ((b"\xff","INVALID_JSON"),(b'{"nested": NaN}',"NON_INTEGER_NUMBER"),
                           (b"["*2000,"INVALID_JSON"),(b" "*32769,"INPUT_LIMIT")):
            self.check("web",raw,reason)
    def test_missing_terminal(self):
        x=witness("web"); x["events"].pop()
        self.check("web",x,"MISSING_OR_EXTRA_EVENT")
