"""Installed 083 witness. Runs real receiver; patches only observation/fault boundary."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from contextlib import ExitStack
from dataclasses import replace
from unittest.mock import patch

root, scratch = map(lambda p: Path(p).resolve(), sys.argv[1:])
sys.path.insert(0, str(root))
from distillflow import control, fixture_shared_memory as shared
from distillflow import fixture_published_context as ctx, fixture_handoff_receive as w09
from distillflow.contracts import Command
from distillflow.state import FixtureAuthority, Session, State, canonical, digest

assert __debug__
for module in (control, shared, ctx, w09, sys.modules[State.__module__],
               sys.modules[Command.__module__]):
    assert Path(module.__file__).resolve().is_relative_to(root), module.__file__

audit_events = []
guarded = False


def audit(event, args):
    if guarded and (event.startswith(("socket.", "os.spawn", "os.exec", "subprocess."))
                    or event in ("os.system", "os.remove", "os.rename", "os.mkdir",
                                 "os.rmdir", "os.link", "os.symlink")
                    or (event == "open" and args[2] &
                        (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))):
        audit_events.append(event)
        raise AssertionError("forbidden external effect: " + event)


sys.addaudithook(audit)


def snapshot(state, folder):
    # Include the actual SQLite database and all on-disk scratch files.
    return (tuple(state._db.iterdump()), state._db.total_changes,
            {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in folder.rglob("*") if p.is_file()})


def run(case, folder):
    global guarded
    alice = Session("fixture-alice", "fixture-p1")
    bob = Session("fixture-bob", "fixture-p2")
    artifact = "fixture-note"
    note = b"public synthetic memory"
    task = "fixture-review-note"
    task_raw = b"Goal: Review the public note.\nRequirement: Keep 42 unchanged.\n"
    purpose = "fixture-review"
    field = "/context/published_note"
    authority = FixtureAuthority()
    authority.set_grant(alice, read=True, write=True, export=True)
    authority.set_grant(bob, read=True)
    state = State(folder / "fixture.sqlite3", authority, create=True)
    try:
        state.create_project(alice)
        state.submit(alice, Command("1", "083-artifact", alice.principal_id, alice.project_id,
                     "0", "put_artifact", dict(id=artifact, bytes_hex=note.hex(),
                     content_type="text/plain", source="fixture-w08",
                     retention_class="synthetic_exportable")))
        memory = shared.FixtureSharedMemory(state, publisher=alice)
        policy = control.FixturePolicy(authority)
        policy.set_task(bob, task, 1)
        obs = []
        with ExitStack() as stack:
            tick = stack.enter_context(patch.object(shared, "monotonic_ns", return_value=1000))
            clock = stack.enter_context(patch.object(control, "monotonic", return_value=100.0))
            rec = memory.publish(alice, artifact_id=artifact, source_sha256=digest(note),
                                 recipient=bob, purpose=purpose, expected_epoch=0,
                                 lifetime_ns=None if case == "nonfinite" else 1000)
            reader = ctx.bind_publication(memory, rec, policy)
            op = reader.operation
            ticket = policy.approve(op, owner_scope_ref="083-synthetic-owner")
            approval = policy._tickets[ticket][3]
            selected, publication = op, rec
            if case == "recipient":
                selected = replace(op, session=Session("fixture-eve", bob.project_id))
            elif case == "project":
                selected = replace(op, session=Session(bob.principal_id, "fixture-p3"))
            elif case == "task":
                selected = replace(op, task="fixture-other-task")
            elif case == "route":
                selected = replace(op, destination="/context/cached_note")
            elif case == "version":
                publication = replace(rec, epoch=rec.epoch + 1)
            elif case == "purpose":
                publication = replace(rec, purpose="fixture-other-purpose")
            elif case == "ticket-binding":
                other = ctx.bind_publication(memory, rec, policy)
                selected, reader = other.operation, other
            elif case == "publication-expired":
                tick.return_value = rec.deadline_ns
            elif case == "ticket-expired":
                clock.return_value = 130.0
            elif case == "revoked":
                memory.revoke(alice, artifact_id=artifact, expected_epoch=rec.epoch)
            elif case == "stopped":
                policy.stop(bob, task)

            for obj, name in ((state, "read_artifact"), (memory, "derive"), (memory, "consume"),
                              (policy, "_consume")):
                original = getattr(obj, name)

                def watch(*args, _fn=original, _name=name, **kwargs):
                    assert authority._lock._is_owned(), _name
                    obs.append(_name)
                    return _fn(*args, **kwargs)

                stack.enter_context(patch.object(obj, name, watch))

            actual_receive = w09._receive
            expected_ir = json.loads(ctx._intent())
            expected_context = {"published_note": note.decode("utf-8")}
            orig_current = policy._current

            def observe_current(*args, **kwargs):
                assert authority._lock._is_owned()
                result = orig_current(*args, **kwargs)
                if "w09_returned" in obs:
                    obs.append("current_after_receiver")
                return result

            def receiver(payload, source_wire, pin, witnessed_approval):
                assert authority._lock._is_owned()
                obs.append("w09_entered")
                assert pin == op.binding() and witnessed_approval == approval
                assert type(payload) is bytes and type(source_wire) is bytes
                decoded, source = json.loads(payload), json.loads(source_wire)
                assert payload == canonical(decoded)
                assert decoded == dict(profile="DF-W08-CONTEXT/1", task_utf8=task_raw.decode(),
                    intent=expected_ir, context=expected_context, source=source,
                    preparation=dict(operation_sha256=pin, approval_ref=approval, dispatched=False))
                for name, value in dict(publisher=alice.principal_id, project=alice.project_id,
                    recipient=bob.principal_id, recipient_project=bob.project_id, task=task,
                    task_revision=1, task_sha256=digest(task_raw), field=field, route="ref",
                    revision=1, artifact_id=artifact, source="fixture-w08",
                    classification="synthetic_exportable", purpose=purpose, sha256=digest(note),
                    span=[0, len(note)], lineage=state.lineage, generation=state.generation,
                    publication_epoch=rec.epoch, acl_epoch=rec.acl_epoch).items():
                    assert source[name] == value, name
                assert op.resource == artifact + ":" + digest(source_wire)
                result = actual_receive(payload, source_wire, pin, witnessed_approval)
                obs.append("w09_returned")
                if case == "late-revoke":
                    memory.revoke(alice, artifact_id=artifact, expected_epoch=rec.epoch)
                elif case == "late-stop":
                    policy.stop(bob, task)
                return result

            stack.enter_context(patch.object(w09, "_receive", receiver))
            stack.enter_context(patch.object(policy, "_current", observe_current))
            state._db.set_trace_callback(lambda sql: obs.append("state_effect")
                 if sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE",
                                                     "BEGIN", "ALTER", "CREATE", "DROP")) else None)
            before = snapshot(state, folder)
            grants_before = tuple(authority.permits(session, flag)
                for session in (alice, bob) for flag in
                ("read", "write", "backup", "export", "execute", "egress"))
            try:
                guarded = True
                result = ctx.receive_task(reader=reader, ticket=ticket,
                                          operation=selected, publication=publication)
            finally:
                guarded = False
                state._db.set_trace_callback(None)
            assert not audit_events and "state_effect" not in obs, (case, audit_events, obs)
            assert snapshot(state, folder) == before, case
            assert grants_before == tuple(authority.permits(session, flag)
                for session in (alice, bob) for flag in
                ("read", "write", "backup", "export", "execute", "egress"))
            reads = obs.count("read_artifact")
            entries = obs.count("w09_entered")
            returns = obs.count("w09_returned")
            outcomes = {"reads": reads, "derive": obs.count("derive"), "consume": obs.count("consume"),
                        "ticket_consumed": ticket not in policy._tickets,
                        "receiver_entries": entries, "receiver_returns": returns,
                        "success": result is not None,
                        "successful_current_after_receiver": obs.count("current_after_receiver")}
            if case in ("positive", "nonfinite", "late-stop", "late-revoke"):
                assert reads == 2 and entries == returns == 1 and outcomes["ticket_consumed"], (case, obs)
                assert outcomes["derive"] == outcomes["consume"] == 1, (case, obs)
                if case.startswith("late-"):
                    assert result is None, (case, obs, result)
                else:
                    assert result == {"status": "RECEIVED_UNSENT", "dispatched": False}, (case, obs, result)
                    assert outcomes["successful_current_after_receiver"] > 0, (case, obs)
                    obs.clear()
                    assert ctx.receive_task(reader=reader, ticket=ticket, operation=op, publication=rec) is None
                    assert not any(event in obs for event in ("read_artifact", "derive", "consume", "w09_entered"))
                    outcomes["replay_zero_reads"] = True
            else:
                assert result is None and reads == entries == returns == 0, (case, obs, result)
                assert outcomes["derive"] == outcomes["consume"] == 0, (case, obs)
                assert not outcomes["ticket_consumed"], (case, obs)
            return outcomes
    finally:
        state.close()


cases = ("positive", "nonfinite", "recipient", "project", "task", "route", "version", "purpose",
         "ticket-binding", "publication-expired", "ticket-expired", "revoked", "stopped",
         "late-revoke", "late-stop")
with tempfile.TemporaryDirectory(prefix="df-w08w09-083-", dir=scratch) as temp:
    evidence = {}
    for case in cases:
        folder = Path(temp) / case
        folder.mkdir()
        evidence[case] = run(case, folder)
assert sys.platform in ("win32", "linux")
print(json.dumps({"status": "INSTALLED_W08_W09_BOUND_RECEIVE_PASS_083",
                  "platform": "windows" if sys.platform == "win32" else "linux",
                  "formal_acceptance": False, "cases": evidence,
                  "durable_state_changes": 0, "external_effect_attempts": 0}, sort_keys=True))
