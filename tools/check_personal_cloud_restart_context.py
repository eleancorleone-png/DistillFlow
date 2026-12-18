"""026: trusted serialized fixture controller and an isolated installed SDK host.

Only the controller writes the archive and current stores. Each fresh host
is an extension of this trusted test fixture, not a recipient-supplied process.
No writer can advance until the synchronous host has delivered its result.
The report contains only measurements, never the archive, ticket or context.
"""
from contextlib import closing, redirect_stdout, redirect_stderr
from importlib.util import module_from_spec, spec_from_file_location
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def helper(name):
    path = Path(__file__).resolve().with_name("check_personal_cloud_" + name + ".py")
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


six = helper("shared_memory_restart")
live = helper("published_context")
check, pin = live.check, live.pin
BODY, RAW, NOTE = live.BODY, live.RAW, live.NOTE
TASK, PURPOSE, FIELD = live.TASK, live.PURPOSE, live.FIELD


def host(api, base, case):
    from distillflow import control, intent, turn_reuse as turn
    from distillflow import fixture_published_context as assembly
    from distillflow import fixture_restart_context as sdk

    rt, pub, state, _ = api
    a, alice, bob = six.authority(state, case)
    check(a._active is None and not a.permits(bob, "write"))
    policy = control.FixturePolicy(a)
    if case != "absent_task":
        policy.set_task(bob, TASK, 1)
    if case == "stopped":
        policy.stop(bob, TASK)
    ap = base / "archive.json"
    cp = base / "external" / "current.json"
    archive = six.read(ap)
    if case == "wrong_backup":
        other = six.read(base / "other.json")
        check(pin(live.encode(other)) != archive["binding"]["backup_sha256"])
        archive["backup"] = other
    report = dict(worker_pid=os.getpid(), archive_sha256=pin(ap.read_bytes()), delivered=False)
    calls, derived, consumed, ranges, assembled, faults = [], [], [], [], [], []
    clock = control.monotonic
    expired = False

    def current():
        nonlocal expired
        calls.append(bool(assembled))
        if case == "missing":
            return None
        if case == "unreadable":
            raise OSError("fixture read failed")
        now = six.read(cp)
        if assembled and case == "expiry":
            expired = True
            faults.append(case)
        if assembled and case == "revoke":
            faults.append(case)
            return dict(now, status="REVOKED", current_epoch=now["current_epoch"] + 1)
        return now

    def deny(value):
        try:
            sdk.bind_restart(value, policy, current=current)
        except pub.PublicationDenied as exc:
            check(str(exc) == "FIXTURE_PUBLICATION_UNAVAILABLE")
            return
        raise AssertionError("unexpected restart binding")

    if case in ("REVOKED", "UNKNOWN", "wrong-authority", "epoch-drift", "absent_task",
                "stopped", "missing", "unreadable", "wrong_backup"):
        deny(archive)
        if case in ("REVOKED", "UNKNOWN"):
            check(calls and six.read(cp)["status"] == case)
            stale = six.read(base / "old.json")
            check(stale["status"] == "ACTIVE" and stale["binding"] == archive["binding"])
            deny(stale)
            deny(dict(archive, current=stale))
            report.update(status=case, stale_active_denied=True)
        if case in ("missing", "unreadable"):
            check(calls)
        return report

    reader = sdk.bind_restart(archive, policy, current=current)
    op = reader.operation
    token = policy.approve(op, owner_scope_ref="fixture-026-read")
    approval = a.fixture_audit()[-1]
    check(approval["outcome"] == "approved_fixture" and approval["operation_digest"] == op.binding())
    derive, consume = rt.RestartReview.derive, rt.RestartReview.consume
    read, canonical = turn.TurnStore.read, assembly.canonical

    def observe_derive(self, actor, *, purpose, route):
        ref = derive(self, actor, purpose=purpose, route=route)
        derived.append((self, actor, purpose, route, ref))
        return ref

    def observe_consume(self, actor, ref, *, purpose, route):
        data = consume(self, actor, ref, purpose=purpose, route=route)
        consumed.append((self, actor, purpose, route, ref, data))
        if case in ("truncate", "substitute"):
            faults.append(case)
            return data[:-1] if case == "truncate" else data.upper()
        return data

    def observe_read(store, scope, sources, requests, *, authorize, load):
        result = read(store, scope, sources, requests, authorize=authorize, load=load)
        ranges.append((scope, result))
        return result

    def observe_assembly(item):
        count = len(assembled)
        encoded = live.observe_final_066(canonical, item, assembled,
                                         disagree=case == "encoded_mismatch_066")
        if len(assembled) != count:
            if case == "stop":
                policy.stop(bob, TASK)
                faults.append(case)
        return encoded

    calls.clear()
    with patch.object(rt.RestartReview, "derive", observe_derive), \
         patch.object(rt.RestartReview, "consume", observe_consume), \
         patch.object(rt, "preview_backup", wraps=rt.preview_backup) as preview, \
         patch.object(turn.TurnStore, "read", observe_read), \
         patch.object(assembly, "canonical", observe_assembly), \
         patch.object(control, "monotonic", lambda: clock() + (61 if expired else 0)):
        payload = reader.prepare(token, operation=op)

    check(preview.call_count >= 2 and consumed and consumed[0][-1] == BODY and token not in policy._tickets)
    if case == "encoded_mismatch_066":
        check(payload is None and len(assembled) == 1
              and live.parse(assembled[0])["task_utf8"] == RAW.decode() + " "
              and len(ranges) == len(consumed) == 1
              and not any(calls))
        report["delivery_binding_066"] = "WHOLLY_WITHHELD_BEFORE_FINAL_KEEPER"
        return report
    if case in ("truncate", "substitute", "stop", "revoke", "expiry"):
        check(payload is None and faults and set(faults) == {case})
        return report
    check(case in ("active", "prewrite") and calls[0] is False and calls[-1] is True)
    result = live.parse(payload)
    baseline = intent.render_intent(intent.Source.capture(TASK, RAW), representation="json")
    check(live.encode(result["intent"]) == baseline.payload)
    live.check_intent(result["intent"])
    b, m = archive["binding"], archive["backup"]["manifest"]
    check(b["lineage"] == m["lineage_id"] and b["backup_sha256"] == pin(live.encode(archive["backup"])))
    identity = result["source"]["binding_id"]
    check(re.fullmatch("[a-f0-9]{32}", identity))
    source = dict(publisher=alice.principal_id, project=alice.project_id,
                  lineage=m["lineage_id"], generation=m["snapshot_generation"],
                  revision=m["project_revision"], backup_sha256=b["backup_sha256"],
                  artifact_id=NOTE, source="fixture-w08", classification="synthetic_exportable",
                  sha256=pin(BODY), span=[0, len(BODY)], purpose=PURPOSE, route="ref",
                  publication_epoch=b["publication_epoch"], acl_epoch=b["acl_epoch"],
                  recipient=bob.principal_id, recipient_project=bob.project_id, task=TASK,
                  task_revision=1, task_sha256=pin(RAW), field=FIELD, binding_id=identity)
    stamp = pin(live.encode(source))
    check(op == control.Operation(bob, TASK, 1, "read", NOTE + ":" + stamp, source["revision"],
                                  "synthetic_exportable", destination=FIELD, expected_digest=pin(BODY)))
    check(assembled == [payload])
    check(payload == live.encode(dict(
        profile="DF-W08-CONTEXT/1", task_utf8=RAW.decode(), intent=result["intent"],
        context={"published_note": BODY.decode()}, source=source,
        preparation=dict(operation_sha256=op.binding(), approval_ref=approval["sequence"],
                         dispatched=False))))
    check(all(args == (archive["backup"], a, alice) and
              kwargs == {"expected_digest": source["backup_sha256"]}
              for args, kwargs in preview.call_args_list))
    check(len(derived) == 1 and consumed == [derived[0] + (BODY,)])
    check(derived[0][1:4] == (bob, PURPOSE, "ref"))
    check(ranges == [(turn.Scope(bob.project_id, TASK, bob.principal_id, stamp),
                      (turn.Slice(NOTE, 0, len(BODY), BODY, 0, len(BODY)),))])
    check(result["context"]["published_note"].encode() == ranges[0][1][0].data == consumed[0][-1])
    check(reader.prepare(token, operation=op) is None and reader.prepare(payload, operation=op) is None)
    check(a._active is None and not a.permits(bob, "write"))
    report.update(delivered=True, status="ACTIVE", task_sha256=pin(RAW), ir_sha256=pin(baseline.payload),
                  context_sha256=pin(payload), source_sha256=pin(BODY), span=source["span"],
                  backup_sha256=source["backup_sha256"], preview_calls=preview.call_count,
                  consume_calls=len(consumed), old_ticket_and_output_denied=True, dispatched=False)
    return report

def controller(api, install, scratch, commit, bundle):
    rt, pub, state, contracts = api
    results = {}

    def launch(case):
        # Single serialized owner, no async revoke path. The child has no
        # inherited Python objects, no DB handle and no keeper write callback.
        before = pin(cp.read_bytes())
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()),
                               str(install), str(base), commit, bundle, case],
                              cwd=base, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        check(not proc.stderr)
        row = live.parse(proc.stdout)
        if proc.returncode:
            raise WorkerFailure(case, row["witness_line"], row["error_kind"])
        check(row["worker_pid"] != os.getpid())
        check(pin(cp.read_bytes()) == before and pin(ap.read_bytes()) == row["archive_sha256"] == original)
        check(row["delivered"] is (case in ("active", "prewrite")))
        return row

    for end in ("REVOKED", "UNKNOWN", "prewrite"):
        a, alice, bob = six.authority(state, "active")
        with TemporaryDirectory(prefix="w026-", dir=scratch) as root, \
             closing(state.State(Path(root) / "source.db", a, create=True)) as db:
            base = Path(root)
            ap, cp = base / "archive.json", base / "external" / "current.json"
            cp.parent.mkdir()
            current = lambda: six.read(cp) if cp.exists() else None
            retain = lambda value: six.write(cp, value)
            db.create_project(alice)
            db.submit(alice, contracts.Command("1", NOTE, alice.principal_id, alice.project_id,
                str(db.revision(alice)), "put_artifact", {"id": NOTE, "bytes_hex": BODY.hex(),
                "content_type": "text/plain", "source": "fixture-w08",
                "retention_class": "synthetic_exportable"}))
            memory = pub.FixtureSharedMemory(db, publisher=alice)
            claim = memory.publish(alice, artifact_id=NOTE, source_sha256=pin(BODY),
                                   recipient=bob, purpose=PURPOSE, expected_epoch=0)
            archive = rt.seal(memory, alice, claim, current=current, retain=retain)
            six.write(ap, archive)
            original = pin(ap.read_bytes())
            check(current()["status"] == "ACTIVE")
            six.write(base / "old.json", current())
            if end != "prewrite":
                results[end + "_before"] = launch("active")
            if end == "REVOKED":
                other = db.backup_project(alice)
                check(other["manifest"]["data_and_ledger_hashes"] ==
                      archive["backup"]["manifest"]["data_and_ledger_hashes"])
                six.write(base / "other.json", other)
                for case in ("wrong_backup", "wrong-authority", "epoch-drift", "absent_task",
                             "stopped", "missing", "unreadable", "truncate", "substitute",
                             "stop", "revoke", "expiry", "encoded_mismatch_066"):
                    results[case] = launch(case)
                rt.revoke(memory, alice, claim, current=current, retain=retain)
            else:
                writes = []

                def interrupted(value):
                    writes.append(value["status"])
                    if end == "UNKNOWN":
                        retain(value)
                    raise OSError("controlled interruption")

                try:
                    rt.revoke(memory, alice, claim, current=current, retain=interrupted)
                except pub.PublicationDenied:
                    check(writes == ["UNKNOWN"])
                else:
                    raise AssertionError("failed revocation acknowledged")
            check(current()["status"] == ("ACTIVE" if end == "prewrite" else end))
            results[end] = launch(end)
    return dict(status="INSTALLED_W08_RESTART_CONTEXT_PASS", candidate_commit=commit,
                bundle_sha256=bundle, controller_pid=os.getpid(), cases=results,
                linux_nonroot=os.name == "posix", serialized_fixture=True,
                global_rollback_proven=False, formal_acceptance=False)


class WorkerFailure(Exception):
    pass


if __name__ == "__main__":
    try:
        _, directory, work, commit, bundle, *variant = sys.argv
        install, scratch = Path(directory).resolve(strict=True), Path(work).resolve(strict=True)
        output = io.StringIO()
        with redirect_stderr(output), redirect_stdout(output):
            live.verify(install, scratch, commit, bundle)
            api = six.load_installed(install, commit, bundle)
            if variant:
                case, = variant
                result = host(api, scratch, case)
            else:
                result = controller(api, install, scratch, commit, bundle)
            live.verify(install, scratch, commit, bundle)
        check(not output.getvalue())
    except Exception as exc:
        tb = exc.__traceback__
        while tb.tb_next and tb.tb_next.tb_frame.f_code.co_filename == __file__:
            tb = tb.tb_next
        case, line, kind = "controller", tb.tb_lineno, type(exc).__name__
        if isinstance(exc, WorkerFailure):
            case, line, kind = exc.args
        print(json.dumps(dict(status="INSTALLED_W08_RESTART_CONTEXT_HOLD", case=case,
                              error_kind=kind, witness_line=line)))
        raise SystemExit(2)
    print(json.dumps(result, sort_keys=True))
