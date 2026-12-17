"""051 independent installed structured consumer: fixed public local examples only."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_personal_cloud_suspension_recovery_048 import private, ENV
sys.path.pop(0)

CASES = {
    "no-backups": (67,b"Goal: run\nRequirement: Do not save backups", "Do not save backups"),
    "no-save": (68,b"Goal: run\nSuggestion: Do save\nRequirement: Do not save", "Do not save"),
    "no-backups-variant": (67,b"Goal: run\nRequirement: Do not save backups", "Do not save backups"),
}

def pin(raw):
    return hashlib.sha256(raw).hexdigest()

def need(ok, code):
    if not ok:
        raise RuntimeError("REFERENCE_051_" + code)

def decode(raw):
    need(len(raw) <= 65536 and len(raw.splitlines()) == 1, "WIRE")
    record = json.loads(raw)
    need(type(record) is dict, "OBJECT")
    return record

def run(launch, caller, work, case, action, stale=None):
    private(work)
    argv = [sys.executable, "-I", "-B", "-S", str(launch), "task-reference-prepare", "--case",
            case, "--workdir", str(work)]
    with subprocess.Popen(argv,cwd=caller,env=ENV,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as proc:
        with ThreadPoolExecutor(1) as pool:
            try:
                before = decode(pool.submit(proc.stdout.readline).result(timeout=20))
                if case not in CASES:
                    out, err = proc.communicate(timeout=8)
                    need(before["status"] in ("NO_MATCH","HOLD") and not before.get("confirm")
                         and not before.get("candidate") and not out and not err, "UNMATCHED")
                    need(before.get("read_observation") in ("NO_READ_REQUESTED","NO_ACCEPTED_READ"), "UNMATCHED_READ")
                    return
                line, history, required = CASES[case]
                current = before["task_original"].encode("utf-8")
                reference = before["reference"]
                need(before["status"] == "MATCH" and before["formal_acceptance"] is False
                     and before["read_observation"] == "NO_READ_REQUESTED"
                     and before["task_sha256"] == pin(current) and required.encode() in current
                     and reference["line"] == line and reference["content_sha256"] == pin(history)
                     and "candidate" not in before, "MATCH")
                challenge = before["confirm"]
                need(re.fullmatch(r"CONFIRM REFERENCE PREPARE [0-9a-f]{64}",challenge), "CHALLENGE")
                if action == "expiry":
                    raw = pool.submit(proc.stdout.readline).result(timeout=before["timeout_seconds"]+15)
                    out, err = proc.communicate(timeout=10)
                    need(not out, "EXPIRY_TRAILING")
                else:
                    value = {"fresh":challenge,"wrong":"invalid","cancel":"CANCEL","eof":None,"stale":stale}[action]
                    raw,err = proc.communicate(None if value is None else (value+"\n").encode(),timeout=20)
                after = decode(raw)
                need(not err and after["formal_acceptance"] is False, "TERMINAL")
                if action != "fresh":
                    need(proc.returncode != 0 and not after.get("candidate") and
                         after.get("read_observation") in ("NO_READ_REQUESTED","NO_ACCEPTED_READ"), "DENIAL")
                    return
                need(proc.returncode == 0 and after["status"] == "PREPARED"
                     and after["read_observation"] == "RECORDED", "PREPARED")
                candidate = after["candidate"].encode()
                parsed = json.loads(candidate)
                old = parsed["history_reference"]
                need(after["output_sha256"] == pin(candidate) and old["role"] == "reference_only"
                     and base64.b64decode(old["original_b64"],validate=True) == history
                     and base64.b64decode(parsed["current_original_b64"],validate=True) == current
                     and any(x["role"] == "confirmed" and required in x["text"]
                             for x in parsed["current"]["records"]), "CONSUMER")
                if case.endswith("variant"):
                    need(any(x["role"] == "confirmed" and "Keep logs" in x["text"]
                             for x in parsed["current"]["records"]), "VARIANT")
                return challenge,current,pin(history)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=6)

def controlled(installed, scratch):
    from unittest.mock import patch
    sys.path.insert(0, str(installed))
    try:
        from distillflow import workspace_research as product, task_reuse as reuse
    finally:
        sys.path.pop(0)
    need(Path(product.__file__).resolve() == installed / "distillflow" / "workspace_research.py","INSTALLED_SOURCE")
    result = {}
    for scenario in ("lawful","revoked_before_read","revoked_after_read"):
        home = scratch / ("module-" + scenario)
        private(home)
        prompts, captured = [], []
        original_discover, original_prepare = reuse.TaskReuse.discover, reuse.TaskReuse.prepare
        def discover(lane, source):
            captured.append(lane)
            out = original_discover(lane,source)
            need(len(lane._broker.fixture_effects()) == 2 and not lane._policy._tickets,"DISCOVERY_NO_EFFECT")
            return out
        def answer(_):
            lane = captured[0]
            need(len(lane._broker.fixture_effects()) == 2 and not lane._policy._tickets and
                 not any(r.get("action") == "read" and r.get("outcome") == "approved_fixture"
                         for r in lane._authority._audit), "PROMPT_NO_READ_OR_TICKET")
            if scenario == "revoked_before_read":
                lane._authority.set_grant(lane._actor)
            return prompts[0]["confirm"].encode("ascii")
        def prepare(lane, source):
            out = original_prepare(lane,source)
            if scenario == "revoked_after_read":
                need(out["read_observation"] == "RECORDED","REAL_READ_BEFORE_REVOKE")
                lane._authority.set_grant(lane._actor)
            return out
        with patch.object(reuse.TaskReuse,"discover",discover), patch.object(reuse.TaskReuse,"prepare",prepare):
            out = product._machine_prepare("no-backups",home,recheck=lambda _:True,emit=prompts.append,read=answer)
            if out is None:
                need(len(prompts) == 2, "MODULE_TERMINAL")
                out = prompts[1]
        lane = captured[0]
        count = len(lane._broker.fixture_effects()) - 2
        need(count == (0 if scenario == "revoked_before_read" else 1) and not lane._policy._tickets,"ONE_READ_MAX")
        need((out.get("status") == "PREPARED") == (scenario == "lawful"),"CONTROLLED_RESULT")
        if scenario != "lawful":
            need(not out.get("candidate"),"REVOKED_DISCLOSURE")
        if scenario == "revoked_after_read":
            need(out["read_observation"] == "RECORDED","RECORDED_NOT_REWRITTEN")
        result[scenario] = dict(broker_reads=count, delivered=scenario == "lawful")
    return result


def verify(installed, scratch):
    scratch.mkdir()
    caller = scratch / "caller"
    caller.mkdir()
    launch = installed / "preview" / "launch.py"
    first, second, variant = [run(launch,caller,scratch / case,case,"fresh") for case in CASES]
    need(len({x[1] for x in (first,second,variant)}) == 3 and first[2] == variant[2]
         and first[2] != second[2], "VARIED_INPUTS_AND_REFERENCES")
    for action in ("wrong","cancel","eof","stale","expiry"):
        run(launch,caller,scratch/action,"no-save" if action == "stale" else "no-backups",action,first[0])
    for case in ("unmatched","unknown-constraint"):
        run(launch,caller,scratch/case,case,"fresh")
    need(not list(caller.iterdir()), "CALLER_UNCHANGED")
    return dict(status="INSTALLED_MACHINE_REFERENCE_PREPARE_PASS_051", cases=list(CASES),
                history_lines=[67,68], observed_preparation="RECORDED",
                supplemental_controlled_installed_module=controlled(installed,scratch),
                deterministic_consumer=True, actual_model=False, formal_acceptance=False)

if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]).resolve()),sort_keys=True))
