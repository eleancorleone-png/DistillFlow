"""Q01 read-only offline P1+D2 join. python3 -IB join.py /path/to/.handoff"""
from pathlib import Path
from hashlib import sha256
import json, subprocess, sys

PINS = [('checkpoints/W07-BC-External-Provisioning-P1-20261212/receipt.json', 'afef70238d8ec2effb77e7ae1226e2ea4225c55316971ea37048803f1783c934'),
        ('checkpoints/W07-BC-External-Provisioning-P1-20261212/packet.cjs', 'd7224c12e75400d638a8595ca4744e45e21df663016f5721ab5f156922d262ff'),
        ('checkpoints/Q01-Commissioned-D2-20261212/independent-evidence-field-map.json', '2ab041865768abf5d5e827b77c99c132169521ad75a33d53c9e2955b2b361295'),
        ('model-tools/q01-terminal-intake-r1/terminal_intake.py', '2389db6d4391bb79a7d97916153e4f0911acb8fe26d6780fe95472d37ae39efa'),
        ('model-tools/q01-terminal-intake-r1/replay.py', '1fa272da72c503916f1e69be9738d7b17461d45e307aea9cae695ae7dd9e164a')]

def check(condition, label):
    if not condition:
        raise ValueError(label)

def join(p, r, d):
    ids = r["current_requests"]["Q01"]
    keys = ["root", "history"]
    check(p["lane"] == "Q01" and p["profile"] == "personal_local_test", "scope")
    check(p["prior_effect"] == "UNKNOWN" and p["status"] == "HOLD_UNKNOWN", "prior")
    check([x["id"] for x in p["requests"]] == ids ==
          ["DF6/W07/personal_local_test/Q01/P1/unknown/" + k for k in keys], "request")
    for obj, flags in ((p, "register consume authenticated authorized qualified"),
                       (r, "authorized qualified"), (d, "")):
        check(all(obj[k] is False for k in (flags+" dispatch retry formal_acceptance").split()), "gate")
    check(d["decision"] == "HOLD_NO_LINK" and d["store_obligations_satisfied"]=="0/5", "D2")
    check(set(d["obligations"]) == {"acquire","consume","read_current","terminal","finish"}, "stores")
    return dict(status="HOLD_NO_LINK", prior_effect="UNKNOWN", dispatch=False, retry=False,
        qualified=False, native="not_run", formal_acceptance=False,
        read_only=[dict(**x, next_read_only=d["next_read_only"][k]) for x,k in zip(p["requests"],keys)],
        missing={k:v["missing"] for k,v in d["obligations"].items()})

def run(read):
    inputs=[]
    for rel, pin in PINS:
        b=read(rel)
        check(sha256(b).hexdigest() == pin, rel)
        inputs.append(b)
    rc, source, mapping, terminal, replay = inputs
    out=subprocess.run(["node","-e",'const m={exports:{}};new Function("module","require",require("fs").readFileSync(0,"utf8"))(m,{main:null});'],input=source+b'\nconsole.log(JSON.stringify(module.exports.packet("Q01")));\n',
                       stdout=subprocess.PIPE,timeout=5,check=True)
    p,r,d = map(json.loads,(out.stdout,rc,mapping))
    result=join(p,r,d)
    for bad in [dict(p,lane="Q03_FILE"),dict(p,profile="formal"),dict(p,requests=p["requests"][::-1]),
                dict(p,requests=p["requests"][:1]),dict(p,prior_effect="NONE"),dict(p,dispatch=True),
                dict(p,retry=0),dict(p,register=True)]:
        try: join(bad,r,d)
        except ValueError: pass
        else: raise AssertionError("negative case missed")
    # Reuse the frozen fixture builder only; no archive unpacking or compiler invocation.
    import ast
    code=ast.parse(replay)
    code.body=[x for x in code.body if isinstance(x,ast.FunctionDef) and x.name=="raw"]
    env={}
    exec(terminal,env)
    exec(compile(code,"fixture","exec"),env)
    raw=env["raw"]()
    for ack in (b"synthetic control ACK only",b"X"*65536,b"X"*65537):
        pins=env["Expected"](raw[8:24],sha256(raw).digest(),sha256(ack).digest())
        reason="caller_pins_match_only_not_provenance" if len(ack)<=65536 else "missing_or_oversized_raw_sender_ack"
        check(env["inspect"](raw,ack,pins)==dict(reason=reason, status="HOLD_NO_LINK",
            authority=False,linked=False,dispatch=False,retry=False,cleanup_proven=False),"self-pin")
    result.update(negative_joins=8, synthetic_ack_checks=3, input_pins=5)
    print(json.dumps(result,sort_keys=True,indent=2))

if __name__=="__main__":
    run(lambda rel:(Path(sys.argv[1])/rel).read_bytes())
