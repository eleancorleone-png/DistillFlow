"""054 actual installed CLI + independent instrumentation of installed fixture."""
import base64
import json
import re
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_personal_cloud_machine_reference_051 import CASES, consume_unsent, pin, private, ENV
sys.path.pop(0)

CASES = [CASES["no-backups"], CASES["no-save"]]
ORIGINALS = (b"Goal: run\nRequirement: Do not save backups\n",
             b"Goal: run\nSuggestion: Do save\nRequirement: Do not save\n")
MARKERS = {"turn", "sequence_sha256"}
PREFIX = "CONFIRM UNSENT REFERENCE REQUEST "


def need(ok, code):
    if not ok:
        raise RuntimeError("REFERENCE_054_" + code)


def unpack(raw):
    need(0 < len(raw) <= 65536, "WIRE")
    def unique(pairs):
        out = dict(pairs)
        need(len(out) == len(pairs), "DUPLICATE_KEY")
        return out
    out = json.loads(raw, object_pairs_hook=unique)
    need(type(out) is dict, "OBJECT")
    return out


def binding(record, turn, sequence=None):
    need(type(record.get("turn")) is int and record["turn"] == turn
         and re.fullmatch("[0-9a-f]{64}", record.get("sequence_sha256", ""))
         and (sequence is None or record["sequence_sha256"] == sequence)
         and record.get("formal_acceptance") is False, "BINDING")
    return record["sequence_sha256"]


def invitation(record, turn, sequence=None):
    sequence = binding(record, turn, sequence)
    line, history, _ = CASES[turn - 1]
    need(record.get("status") == "MATCH" and record.get("read_observation") == "NO_READ_REQUESTED"
         and record.get("purpose") == "READ_REFERENCE_AND_COMPILE_UNSENT"
         and not {"candidate", "instruction_request", "reference_only"}.intersection(record)
         and record["task_original"].encode() == ORIGINALS[turn - 1]
         and record["task_sha256"] == pin(ORIGINALS[turn - 1])
         and record["reference"]["line"] == line
         and record["reference"]["content_sha256"] == pin(history)
         and re.fullmatch(PREFIX + "[0-9a-f]{64}", record["confirm"]), "INVITATION")
    if turn == 2:
        need(record["reference"]["resource"] == "fixtures/w06-suggestion.txt", "SECOND_RESOURCE")
    return sequence


def packet(record, invitation_record):
    turn = invitation_record["turn"]
    binding(record, turn, invitation_record["sequence_sha256"])
    _, history, required = CASES[turn - 1]
    body = {k: v for k, v in record.items() if k not in MARKERS}
    consume_unsent(body, invitation_record, ORIGINALS[turn - 1], history, required)
    if turn == 2:
        prior = CASES[0][1]
        need(all(prior not in base64.b64decode(body[key]["original_b64"], validate=True)
                 for key in ("reference_only","instruction_request")), "NO_PRIOR_PAYLOAD")


def hold(record, turn, sequence, observed):
    binding(record, turn, sequence)
    need(record.get("status") == "HOLD"
         and record.get("read_observation") in observed
         and not {"candidate", "instruction_request", "reference_only", "confirm"}.intersection(record),
         "HOLD_NO_PACKET")


def cli(installed, caller, home, first, second=None, prior=None):
    private(home)
    launch = installed / "preview" / "launch.py"
    args = [sys.executable, "-I", "-B", "-S", str(launch), "task-reference-prepare",
            "--pair", "--workdir", str(home)]
    with subprocess.Popen(args, cwd=caller, env=ENV, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        with ThreadPoolExecutor(1) as pool:
            def receive(seconds=15):
                return unpack(pool.submit(proc.stdout.readline).result(timeout=seconds))
            def answer(value, shown, old):
                if value == "eof":
                    proc.stdin.close()
                elif value != "timeout":
                    raw = {"fresh": shown["confirm"], "replay": old,
                           "wrong": "INVALID", "cancel": "CANCEL"}[value]
                    proc.stdin.write((raw + "\n").encode("ascii"))
                    proc.stdin.flush()
            try:
                a = receive()
                seq = invitation(a, 1)
                answer(first, a, prior)
                if first != "fresh":
                    hold(receive(a["timeout_seconds"] + 12), 1, seq,
                         ("NO_READ_REQUESTED", "NO_ACCEPTED_READ"))
                else:
                    packet(receive(), a)
                    b = receive()
                    invitation(b, 2, seq)
                    need(b["confirm"] != a["confirm"] and b["reference"] != a["reference"], "NEW_CHALLENGE")
                    answer(second, b, a["confirm"])
                    terminal = receive(b["timeout_seconds"] + 12)
                    if second == "fresh":
                        packet(terminal, b)
                    else:
                        hold(terminal, 2, seq, ("NO_READ_REQUESTED", "NO_ACCEPTED_READ"))
                proc.wait(timeout=12)
                need(not proc.stdout.read(1) and not proc.stderr.read(1)
                     and (proc.returncode == 0) == (first == second == "fresh"), "EXIT")
                return a["confirm"], seq
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=6)


def controlled(installed, scratch, scenario):
    from unittest.mock import patch
    from contextlib import ExitStack
    sys.path.insert(0, str(installed))
    try:
        from distillflow import workspace_research as product, task_reuse as reuse
    finally:
        sys.path.pop(0)
    need(Path(product.__file__).resolve() == installed / "distillflow" / "workspace_research.py",
         "INSTALLED_SOURCE")
    home = scratch / ("controlled-" + scenario)
    private(home)
    frames, lanes, seeds, opens, real_reads, revision = [], [], [], [], [], []
    approve, prepare, discover = reuse.TaskReuse.approve, reuse.TaskReuse.prepare, reuse.TaskReuse.discover
    seed, perform, init = product._seed, product.SyntheticBroker.perform, product.State.__init__
    seed_endpoints, approvals = {}, []

    def tracked_init(state, *args, **kwargs):
        opens.append(state)
        return init(state, *args, **kwargs)

    def tracked_seed(state, broker):
        seeds.append((state, broker, state._lease))
        items = seed(state, broker)
        seed_endpoints.update(broker._files)
        return items

    def tracked_discover(lane, source):
        if lanes:
            need(lanes[-1]._phase == "closed" and lanes[-1]._ticket is None
                 and lanes[-1]._issued not in lanes[-1]._policy._tickets, "PRIOR_TICKET_CLOSED")
        lanes.append(lane)
        result = discover(lane, source)
        revision.append((lane._revision, lane._state.revision(lane._actor)))
        need(not lane._policy._tickets and lane._state is seeds[0][0]
             and lane._broker is seeds[0][1] and lane._state._lease is seeds[0][2],
             "SAME_STATE_LEASE_AND_QUIET_DISCOVERY")
        return result

    def tracked_approve(lane, policy, **kwargs):
        need(len(approvals) == len(lanes) - 1 and not policy._tickets
             and not lane._authority.permits(lane._actor, "write"), "DISTINCT_APPROVAL")
        result = approve(lane, policy, **kwargs)
        approvals.append(lane._approval)
        need(len(policy._tickets) == 1, "ONE_TICKET")
        return result

    def tracked_perform(broker, op, ticket):
        before = len(broker.fixture_effects())
        if op.action != "read":
            return perform(broker, op, ticket)
        lane = lanes[-1]
        turn = len(lanes)
        want = reuse._EXAMPLES[turn - 1].pin
        observed = perform(broker, op, ticket)
        receipt = observed["receipt"]
        need(op.binding() == lane._read(want).binding() == receipt["operation_digest"]
             and receipt["approval_ref"] == lane._approval == approvals[-1]
             and want.content_sha256 == receipt["before_digest"] == pin(observed["content"])
             and observed["content"] == CASES[turn - 1][1]
             and len(broker.fixture_effects()) == before + 1
             and receipt == lane._authority._audit[receipt["sequence"] - 1],
             "REAL_EFFECT_AND_RECEIPT")
        real_reads.append((turn, receipt["approval_ref"], receipt["sequence"]))
        return observed

    def tracked_prepare(lane, source):
        out = prepare(lane, source)
        if scenario == "revoke_after_second_read" and len(lanes) == 2:
            need(out["read_observation"] == "RECORDED" and len(real_reads) == 2, "SECOND_READ_OCCURRED")
            lane._authority.set_grant(lane._actor)
        return out

    def read(_):
        frame = frames[-1]
        turn = len(lanes)
        lane = lanes[-1]
        invitation(frame, turn, frames[0]["sequence_sha256"])
        need(len(real_reads) == len(approvals) == turn - 1 and not lane._policy._tickets,
             "NO_APPROVAL_OR_READ_BEFORE_CONFIRMATION")
        if turn == 1 and scenario == "first_denial":
            return None
        if turn == 2:
            if scenario == "replay":
                return frames[0]["confirm"].encode("ascii")
            if scenario == "revoke_before_second_read":
                lane._authority.set_grant(lane._actor)
            if scenario == "stale_second_task":
                lane._policy.set_task(lane._actor, lane._source.task_id, lane._revision + 1)
            if scenario == "wrong_second_asset":
                key = (lane._actor.project_id, frame["reference"]["resource"])
                lane._broker._files[key] = seed_endpoints[(lane._actor.project_id,
                                                        frames[0]["reference"]["resource"])]
        return frame["confirm"].encode("ascii")

    def recheck(names):
        if scenario == "state_pin_refused" and len(frames) == 3:
            return False
        return set(p.name for p in home.iterdir()) == set(names)

    with ExitStack() as patches:
        for owner, name, hook in ((product, "_seed", tracked_seed),
                                  (product.State, "__init__", tracked_init),
                                  (reuse.TaskReuse, "discover", tracked_discover),
                                  (reuse.TaskReuse, "approve", tracked_approve),
                                  (reuse.TaskReuse, "prepare", tracked_prepare),
                                  (product.SyntheticBroker, "perform", tracked_perform)):
            patches.enter_context(patch.object(owner, name, hook))
        result = product._machine_prepare(None, home, recheck=recheck, emit=frames.append, read=read, pair=True)
    expected = {"lawful": 2, "revoke_after_second_read": 2, "first_denial": 0}.get(scenario, 1)
    need(len(seeds) == len(opens) == 1 and opens[0] is seeds[0][0]
         and len(seeds[0][1].fixture_effects()) == 2 + expected
         and [x[0] for x in real_reads] == list(range(1, expected + 1))
         and all(l._phase == "closed" and l._ticket is None and not l._policy._tickets for l in lanes),
         "COUNTS_CLEANUP")
    if len(revision) == 2:
        need(revision[1][0] > revision[0][0] and revision[1][1] == revision[0][1] == 2,
             "TURN_REVISION_NOT_PROJECT_REVISION")
    if scenario == "first_denial":
        need(len(frames) == 1, "NO_SECOND_INVITATION")
        hold(result, 1, frames[0]["sequence_sha256"], ("NO_READ_REQUESTED","NO_ACCEPTED_READ"))
    else:
        need(len(frames) == (4 if scenario == "lawful" else 3), "FRAME_COUNT")
        packet(frames[1], frames[0])
        if scenario == "lawful":
            need(result is None and len(set(approvals)) == 2, "SUCCESS")
            packet(frames[3], frames[2])
        else:
            hold(result, 2, frames[0]["sequence_sha256"],
                 ("RECORDED",) if expected == 2 else ("NO_READ_REQUESTED", "NO_ACCEPTED_READ"))
    return dict(state_opens=len(opens), seed_calls=len(seeds), seed_writes=2,
                approved_reads=expected, turn_approvals=len(approvals),
                verified_installed_receipts=len(real_reads),
                distinct_ordered_approval_receipts=len(set(approvals)) == len(approvals),
                approved_task_revisions=[x[0] for x in revision[:len(approvals)]],
                retained_completed_first_packet=scenario != "first_denial")


def verify(installed, scratch):
    scratch.mkdir()
    caller = scratch / "caller"
    caller.mkdir()
    first, seq = cli(installed, caller, scratch / "lawful", "fresh", "fresh")
    cases = (("wrong", None), ("eof", None), ("replay", None), ("fresh", "wrong"),
             ("fresh", "eof"), ("fresh", "cancel"), ("fresh", "replay"), ("fresh", "timeout"))
    seen = {seq}
    for i, (a, b) in enumerate(cases):
        _, identifier = cli(installed, caller, scratch / ("case-" + str(i)), a, b, prior=first)
        need(identifier not in seen, "FRESH_SEQUENCE")
        seen.add(identifier)
    control = {name: controlled(installed, scratch, name)
               for name in ("lawful","first_denial","replay","revoke_before_second_read",
                            "stale_second_task","wrong_second_asset","state_pin_refused",
                            "revoke_after_second_read")}
    need(not list(caller.iterdir()), "CALLER_UNCHANGED")
    return dict(status="INSTALLED_TWO_TURN_REFERENCE_PASS_054",
                cli_completed_turns=2, cli_denial_cases=len(cases), history_lines=[67, 68],
                actual_installed_instrumentation=control, dispatch=False, release=False,
                actual_model=False, formal_acceptance=False, persistence_claim=False,
                physical_io_claim=False, savings_claim=False)


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve(strict=True),
                            Path(sys.argv[2]).resolve()), sort_keys=True))
