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

def _strict_json(raw):
    def unique(pairs):
        out = dict(pairs)
        need(len(out) == len(pairs), "052_DUPLICATE_KEY")
        return out
    return json.loads(raw, object_pairs_hook=unique)


def consume_unsent(after, before, current, history, required):
    need(set(after) == {"status", "read_observation", "formal_acceptance", "dispatch",
                       "release", "instruction_request", "reference_only"}
         and after["status"] == "UNSENT" and after["read_observation"] == "RECORDED"
         and after["dispatch"] is False and after["release"] is False, "052_UNSENT")
    instruction, ref = after["instruction_request"], after["reference_only"]
    need(set(instruction) == {"original_b64", "sha256", "source_sha256"}
         and set(ref) == {"role", "original_b64", "sha256", "source"},
         "052_SEPARATION")
    payload = base64.b64decode(instruction["original_b64"], validate=True)
    material = base64.b64decode(ref["original_b64"], validate=True)
    doc = _strict_json(payload)
    need(set(doc) == {"schema_version", "task_id", "source_sha256", "records",
                     "protected_spans", "ambiguities"}
         and payload == json.dumps(doc, sort_keys=True, ensure_ascii=False,
                                   separators=(",", ":"), allow_nan=False).encode("utf-8")
         and instruction["sha256"] == pin(payload)
         and instruction["source_sha256"] == doc["source_sha256"] == pin(current)
         and not doc["ambiguities"]
         and any(x["role"] == "confirmed" and required in x["text"] for x in doc["records"])
         and ref["role"] == "reference_only" and ref["source"] == before["reference"]
         and material == history and ref["sha256"] == pin(history), "052_NATIVE_AND_REFERENCE")
    return doc


def run(launch, caller, work, case, action, stale=None, *, unsent=False):
    private(work)
    argv = [sys.executable, "-I", "-B", "-S", str(launch), "task-reference-prepare", "--case",
            case, "--workdir", str(work)]
    if unsent:
        argv.append("--unsent-request")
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
                framing = ("CONFIRM UNSENT REFERENCE REQUEST " if unsent else
                           "CONFIRM REFERENCE PREPARE ")
                need(re.fullmatch(framing + "[0-9a-f]{64}",challenge), "CHALLENGE")
                if unsent:
                    need(before.get("purpose") == "READ_REFERENCE_AND_COMPILE_UNSENT"
                         and "instruction_request" not in before and "reference_only" not in before,
                         "052_NOT_PREPARED_BEFORE_CONSENT")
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
                    need(proc.returncode != 0 and not after.get("candidate") and not after.get("instruction_request") and not after.get("reference_only") and
                         after.get("read_observation") in ("NO_READ_REQUESTED","NO_ACCEPTED_READ"), "DENIAL")
                    return
                if unsent:
                    need(proc.returncode == 0, "052_EXIT")
                    parsed = consume_unsent(after, before, current, history, required)
                    if case.endswith("variant"):
                        need(b"\r\n" in current and any(
                             row["role"] == "confirmed" and "Keep logs" in row["text"]
                             for row in parsed["records"]), "052_VARIANT")
                    return challenge, current, pin(history)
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

def controlled(installed, scratch, *, unsent=False):
    from unittest.mock import patch
    sys.path.insert(0, str(installed))
    try:
        from distillflow import workspace_research as product, task_reuse as reuse
    finally:
        sys.path.pop(0)
    need(Path(product.__file__).resolve() == installed / "distillflow" / "workspace_research.py","INSTALLED_SOURCE")
    result = {}
    scenarios = ("lawful","revoked_before_read","revoked_after_read")
    if unsent:
        scenarios += ("malformed_proposed_json", "native_byte_limit")
    else:
        scenarios += ("final_approval_expiry_068",)
    for scenario in scenarios:
        home = scratch / (("dryrun-module-" if unsent else "module-") + scenario)
        private(home)
        prompts, captured = [], []
        expiry = {}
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
            if scenario == "final_approval_expiry_068":
                need(out["status"] == "PREPARED" and out["read_observation"] == "RECORDED"
                     and not lane._policy._tickets, "068_REAL_READ")
                audit = lane._authority._audit
                approval = audit[lane._approval - 1]
                linked = [row for row in audit if row.get("approval_ref") == lane._approval
                          and row.get("action") == "read" and row.get("outcome") == "allowed_synthetic"]
                need(approval["sequence"] == lane._approval and approval["outcome"] == "approved_fixture"
                     and len(linked) == 1 and linked[0]["operation_digest"] == approval["operation_digest"],
                     "068_BOUND_APPROVAL_AND_READ_AUDIT")
                expiry.update(candidate=out["candidate"].encode("utf-8"),
                              audit=product.canonical(lane._authority._audit),
                              effects=product.canonical(lane._broker.fixture_effects()))
            if scenario == "revoked_after_read":
                need(out["read_observation"] == "RECORDED","REAL_READ_BEFORE_REVOKE")
                lane._authority.set_grant(lane._actor)
            return out
        from contextlib import ExitStack
        failures = []
        with ExitStack() as patches:
            patches.enter_context(patch.object(reuse.TaskReuse,"discover",discover))
            patches.enter_context(patch.object(reuse.TaskReuse,"prepare",prepare))
            if scenario == "final_approval_expiry_068":
                clock, original_decode = reuse.control.monotonic, product._decode
                def approval_clock():
                    if "boundary" in expiry:
                        expiry["clock_checks"] += 1
                        return expiry["boundary"]
                    return clock()
                def decode_after_preassembly(raw):
                    doc = original_decode(raw)
                    if raw == expiry.get("candidate"):
                        lane = captured[0]
                        need("boundary" not in expiry and clock() < lane._expires,
                             "068_CURRENT_BEFORE_ASSEMBLY")
                        expiry.update(boundary=lane._expires, clock_checks=0, final_gates=0)
                    return doc
                patches.enter_context(patch.object(reuse.control, "monotonic", approval_clock))
                patches.enter_context(patch.object(product, "_decode", decode_after_preassembly))
            if scenario in ("malformed_proposed_json", "native_byte_limit"):
                render = product.render_intent
                def deliberately_invalid(source, **kwargs):
                    if kwargs.get("proposed_json") is not None:
                        if scenario == "malformed_proposed_json":
                            kwargs["proposed_json"] = b"{"
                        else:
                            kwargs["limit"] = 1
                        measured = render(source, **kwargs)
                        need(measured.mode == "blocked" and not measured.payload, "052_REAL_NATIVE_REJECTION")
                        failures.append(measured.reason)
                        return measured
                    return render(source, **kwargs)
                patches.enter_context(patch.object(product, "render_intent", deliberately_invalid))
            def shell_recheck(_):
                if "boundary" in expiry:
                    expiry["final_gates"] += 1
                return True
            out = product._machine_prepare("no-backups",home,recheck=shell_recheck,emit=prompts.append,
                                           read=answer,unsent=unsent)
            if out is None:
                need(len(prompts) == 2, "MODULE_TERMINAL")
                out = prompts[1]
        lane = captured[0]
        count = len(lane._broker.fixture_effects()) - 2
        need(count == (0 if scenario == "revoked_before_read" else 1) and not lane._policy._tickets,"ONE_READ_MAX")
        need((out.get("status") == ("UNSENT" if unsent else "PREPARED"))
             == (scenario == "lawful"),"CONTROLLED_RESULT")
        if scenario in ("malformed_proposed_json", "native_byte_limit"):
            need(len(failures) == 1 and out.get("read_observation") == "RECORDED",
                 "052_NATIVE_FAULT_NO_PACKAGE_AFTER_READ")
        if scenario != "lawful":
            need(not out.get("candidate") and not out.get("instruction_request") and not out.get("reference_only"),"REVOKED_DISCLOSURE")
        if scenario == "revoked_after_read":
            need(out["read_observation"] == "RECORDED","RECORDED_NOT_REWRITTEN")
        result[scenario] = dict(broker_reads=count, delivered=scenario == "lawful")
        if scenario == "final_approval_expiry_068":
            need(expiry.get("clock_checks") == expiry.get("final_gates") == 1
                 and expiry["audit"] == product.canonical(lane._authority._audit)
                 and expiry["effects"] == product.canonical(lane._broker.fixture_effects())
                 and len(prompts) == 1 and out == dict(status="HOLD", reason="REFERENCE_UNAVAILABLE",
                                                      read_observation="RECORDED", formal_acceptance=False),
                 "068_WITHHELD_AT_FINAL_APPROVAL")
            result[scenario].update(read_observation="RECORDED", approval_clock_checks=1,
                                    global_gate_reached=True, approval_audit_unchanged=True)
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
    dry = [run(launch, caller, scratch / ("dry-" + case), case, "fresh", unsent=True) for case in CASES]
    need(len({x[1] for x in dry}) == 3 and dry[0][2] == dry[2][2] != dry[1][2], "052_DIVERSE_CASES")
    run(launch, caller, scratch / "cross-mode", "no-backups", "stale", first[0], unsent=True)
    for case in ("unmatched", "unknown-constraint"):
        run(launch, caller, scratch / ("dry-" + case), case, "fresh", unsent=True)
    dry_control = controlled(installed,scratch,unsent=True)
    need(not list(caller.iterdir()), "CALLER_UNCHANGED")
    return dict(status="INSTALLED_MACHINE_REFERENCE_PREPARE_PASS_051", cases=list(CASES),
                history_lines=[67,68], observed_preparation="RECORDED",
                supplemental_controlled_installed_module=controlled(installed,scratch),
                dryrun_052=dict(status="INSTALLED_REFERENCE_REQUEST_DRYRUN_PASS_052",
                                native_w06_and_separate_reference=True, history_lines=[67,68],
                                deterministic_consumer=True, dispatch=False, actual_model=False,
                                cross_mode_old_confirmation_denied=True,
                                supplemental_controlled_installed_module=dry_control),
                deterministic_consumer=True, actual_model=False, formal_acceptance=False)

if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]).resolve()),sort_keys=True))
