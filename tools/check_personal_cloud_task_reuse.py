"""030 synthetic SDK witness, not an authority or physical I/O meter.

Reuse the 025 installed-file verifier. Expected fixture bytes, records and
matching outcomes are test-owned. Observe SQL and FixtureFile on separate
replays, never in place of real clean installed positive runs.
"""
from base64 import b64encode
from contextlib import ExitStack, closing, redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

LABEL = "distillflow-personal-cloud@0.58.0"


def check(value):
    if not value:
        raise AssertionError("installed witness mismatch")


def pin(data):
    return sha256(data).hexdigest()


def encode(item):
    return json.dumps(item, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()


def parse(raw):
    def unique(pairs):
        check(len(dict(pairs)) == len(pairs))
        return dict(pairs)
    check(type(raw) is bytes and raw)
    return json.loads(raw.decode(), object_pairs_hook=unique)


def verify(install, work, commit, bundle):
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    check(os.name == "nt" or os.geteuid() != 0)
    check(install.name == LABEL and install != work and install not in work.parents)
    check(re.fullmatch("[a-f0-9]{40}", commit) and re.fullmatch("[a-f0-9]{64}", bundle))
    record = parse((install / "bundle-manifest.json").read_bytes())
    files = record["package"]["files"]
    check(record["sha256"] == bundle and record["workspace_relative_path"] == LABEL)
    check("SOURCE-PROVENANCE.json" in files)
    for name, expected in files.items():
        member = install / name
        check(member.resolve(strict=True) == member and pin(member.read_bytes()) == expected)
    check(parse((install / "SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"] == commit)
    for name, module in list(sys.modules.items()):
        if name == "distillflow" or name.startswith("distillflow."):
            path = Path(module.__file__).resolve(strict=True)
            check(path.relative_to(install).as_posix() in files)


TASK = "fixture-prepare"
PROJECT = "fixture-w10"
CLASS = "synthetic_local_only"
HISTORY = "963685eecf5599109d6c8837c550fdc153bff5fc"
PATH = "tests/test_W06.py::IntentTests.test_clarification_and_literal_near_misses"
BODIES = (b"Goal: run\nRequirement: Do not save backups",
          b"Goal: run\nSuggestion: Do save\nRequirement: Do not save")
FILES = ("fixtures/w06-literal.txt", "fixtures/w06-suggestion.txt")
ROLES = ((("goal", "run"), ("confirmed", "Do not save backups")),
         (("goal", "run"), ("suggested", "Do save"), ("confirmed", "Do not save")))
WHY = ("RUN_WITHOUT_BACKUPS", "SAVE_SUGGESTED_BUT_FORBIDDEN")
CURRENT = tuple(data.replace(b"\n", b"\r\n") + b"\r\nRequirement: Keep logs\r\n"
                for data in BODIES)


def b64(raw):
    return b64encode(raw).decode("ascii")


def expected_ir(task, data, pairs, extra=()):
    # All test inputs here are plain ASCII records, with no automatic literals.
    rows, atoms = [], []
    for kind, start, end in extra:
        raw = data[start:end]
        atoms.append(dict(kind=kind, start=start, end=end, sha256=pin(raw), bytes_b64=b64(raw)))
    offset = 0
    for role, text in pairs:
        raw = text.encode()
        start = data.index(raw, offset)
        offset = start + len(raw)
        rows.append(dict(role=role, text=text, ranges=[[start, offset]]))
        atoms.append(dict(kind=role, start=start, end=offset, sha256=pin(raw), bytes_b64=b64(raw)))
    return dict(schema_version="1", task_id=task, source_sha256=pin(data), records=rows,
                protected_spans=atoms, ambiguities=[])


def check_material(result, index, source, baseline):
    raw = BODIES[index]
    history = expected_ir("fixture-l0", raw, ROLES[index])
    task = expected_ir(TASK, CURRENT[index], ROLES[index] + (("confirmed", "Keep logs"),),
                       (("literal", 6, 9),))
    check(baseline.mode == "json" and baseline.payload == encode(task))
    original = dict(current=task, current_original_b64=b64(CURRENT[index]))
    check(source.raw == CURRENT[index] and source.sha256 == pin(CURRENT[index]))
    anchor = dict(history_commit=HISTORY, history_path=PATH, project_id=PROJECT, scope="fixture-l0",
                  resource=FILES[index], classification=CLASS, version=1, byte_count=len(raw),
                  content_sha256=pin(raw))
    ref = dict(role="reference_only", source=anchor, original_b64=b64(raw), analysis=history)
    payload = result["candidate"].encode()
    expected = dict(original, history_reference=ref)
    check(encode(parse(payload)) == encode(expected))
    check(result["output_sha256"] == pin(payload) and result["source"] == anchor
          and result["content_sha256"] == pin(raw))
    return dict(line=67 + index, current_sha256=pin(source.raw),
                no_reference_sha256=pin(encode(original)), output_sha256=pin(payload),
                asset_sha256=pin(raw), selected_effects=1)


def no_delivery(out, status):
    check(out["status"] == status and out["formal_acceptance"] is False)
    check(not set(out).intersection(("candidate", "output_sha256", "source", "history_reference")))
    data = encode(out)
    for raw, path in zip(BODIES, FILES):
        for forbidden in (b64(raw), pin(raw), path, "Goal: run", "Do not save", "Do save"):
            check(forbidden.encode() not in data)


def check_queries(traces):
    selects = [" ".join(x.lower().split()) for x in traces if x.lstrip().lower().startswith("select")]
    narrow = [s for s in selects if re.search(r"\b(?:command|record)\b", s)]
    check(narrow and all(s.startswith("select 1 from command") and "join record" in s
                         and "c.principal" in s and "'fixture-operator'" in s
                         and "c.project" in s and "'fixture-w10'" in s
                         and "c.request_hash" in s and "c.result" in s and "r.body" in s
                         and ("'w10-example:67'" in s or "'w10-example:68'" in s)
                         for s in narrow))
    check(not any(re.search(r"\b(?:artifact|ledger)\b", s) for s in selects))
    return len(narrow)


def run(install, work, commit, bundle):
    verify(install, work, commit, bundle)
    sys.path.insert(0, str(install))
    from distillflow import control, execution, intent, state, task_reuse

    actor = state.Session("fixture-operator", PROJECT)
    accepted, traced, rejected = [], [], {}

    def exercise(db, auth, stack, case, index):
        db.create_project(actor)
        task_reuse.register_examples(db, actor)
        broker = execution.SyntheticBroker(auth)
        policy = broker.policy
        policy.set_task(actor, "fixture-seed", 1)
        for path, raw in zip(FILES, BODIES):
            write = control.Operation(actor, "fixture-seed", 1, "write", path, 0, CLASS,
                                      payload=raw, expected_digest=pin(b""))
            broker.perform(write, policy.approve(write, owner_scope_ref="fixture-seed"))
        auth.set_grant(actor, read=True)
        original = CURRENT[index]
        if case == "unrelated":
            original = original.replace(b"Do not save backups", b"Do not delete logs")
        if case == "two_matches":
            original += b"Suggestion: Do save\r\nRequirement: Do not save\r\n"
        if case == "conflict":
            original += b"Requirement: Do save backups\r\n"
        if case == "ambiguous":
            original += b"Ambiguity: Which copy?\r\n"
        task = intent.Source.capture(TASK, original, (intent.Span("literal", 6, 9),))
        baseline = intent.render_intent(task, representation="json", allow_raw_fallback=False)
        history = control.Operation(actor, TASK, 1, "read", FILES[index], 1, CLASS,
                                    expected_digest=pin(BODIES[index]))
        bodies, traces = [], []
        if case == "instrumented":
            objects = [broker._files[(PROJECT, name)] for name in FILES]
            lookup = execution.FixtureFile.__getattribute__

            def observe(file, name):
                if name == "content":
                    bodies.append(next((i for i, obj in enumerate(objects) if obj is file), -1))
                return lookup(file, name)

            stack.enter_context(patch.object(execution.FixtureFile, "__getattribute__", observe))
            db._db.set_trace_callback(traces.append)
            renders = stack.enter_context(patch.object(task_reuse, "render_intent", wraps=intent.render_intent))

        lane = task_reuse.TaskReuse(db, broker, actor, task, 1)
        if case == "lost_read":
            auth.set_grant(actor, read=False)
        if case == "other_principal":
            db._db.execute("UPDATE command SET principal='fixture-other' WHERE id='w10-example:67'")
        found = lane.discover(task)

        def reads(outcome):
            return [r for r in auth.fixture_audit() if r["action"] == "read" and r["outcome"] == outcome]

        check(not bodies and not reads("approved_fixture") and not policy._tickets
              and len(broker.fixture_effects()) == 2)
        if case in ("unrelated", "two_matches", "conflict", "ambiguous", "lost_read", "other_principal"):
            no_delivery(found, "NO_MATCH" if case == "unrelated" else "HOLD")
            check(found["read_observation"] == "NO_READ_REQUESTED" and found["reason"])
            rejected[case] = found["status"]
            return
        check(found["status"] == "MATCH" and found["reason"] == WHY[index])
        if case == "expired":
            with patch.object(control, "monotonic", return_value=10.0):
                lane.approve(policy, ttl_seconds=1)
            stack.enter_context(patch.object(control, "monotonic", return_value=11.0))
        else:
            lane.approve(policy)
        approval, = reads("approved_fixture")
        check(approval["operation_digest"] == history.binding() and len(broker.fixture_effects()) == 2
              and not bodies)
        given = task
        if case == "same_revision":
            given = intent.Source.capture(TASK, original.replace(b"\r\n", b"\n"), task.protected)
        if case == "other_spans":
            given = intent.Source.capture(TASK, original)
        if case == "wrong_ticket":
            lane._ticket = policy.approve(history, owner_scope_ref="fixture-not-task-bound")
        if case == "regrant":
            auth.set_grant(actor, read=False)
            auth.set_grant(actor, read=True)
        if case == "stop":
            policy.stop(actor, TASK)
        if case == "fence":
            auth.fence()
        if case == "new_revision":
            policy.set_task(actor, TASK, 2)
        if case == "changed_registration":
            db._db.execute("UPDATE command SET request_hash=? WHERE id='w10-example:67'", ("0"*64,))
        if case == "missing_source":
            del broker._files[(PROJECT, FILES[index])]
        if case in ("source_revision", "source_class", "source_digest"):
            key = PROJECT, FILES[index]
            broker._files[key] = execution.FixtureFile(
                b"invalid" if case == "source_digest" else BODIES[index],
                2 if case == "source_revision" else 1,
                "synthetic_exportable" if case == "source_class" else CLASS)
        late = case in ("late_revoke", "late_metadata", "unknown_result", "returned_bytes", "receipt")
        if late:
            actual = broker.perform

            def inject(*args, **kwargs):
                reply = actual(*args, **kwargs)
                if case == "late_revoke":
                    auth.set_grant(actor, read=False)
                if case == "receipt":
                    reply["receipt"]["classification"] = "synthetic_exportable"
                if case == "late_metadata":
                    db._db.execute("UPDATE command SET result=x'7b7d' WHERE id='w10-example:67'")
                if case == "unknown_result":
                    raise RuntimeError("fixture after read")
                if case == "returned_bytes":
                    reply["content"] = b"X" * len(BODIES[index])
                return reply

            spy = stack.enter_context(patch.object(broker, "perform", side_effect=inject))

        result = lane.prepare(given)
        effects = broker.fixture_effects()[2:]
        if case not in ("clean", "instrumented"):
            no_delivery(result, "HOLD")
            observed = result["read_observation"]
            if late:
                check(spy.call_count == len(effects) == 1)
                check(observed == ("UNVERIFIED" if case in ("unknown_result", "receipt") else "RECORDED"))
            else:
                check(not effects and observed in ("NO_READ_REQUESTED", "NO_ACCEPTED_READ"))
            no_delivery(lane.prepare(task), "HOLD")
            check(broker.fixture_effects()[2:] == effects)
            rejected[case] = observed
            return
        check(result["status"] == "PREPARED" and result["read_observation"] == "RECORDED"
              and result["formal_acceptance"] is False and not policy._tickets)
        effect, = effects
        receipt, = reads("allowed_synthetic")
        check(reads("approved_fixture") == [approval] and receipt["sequence"] == result["read_receipt_ref"]
              and receipt["principal"] == actor.principal_id and result["operation_sha256"] == history.binding())
        for record in (effect, receipt):
            check(record["action"] == "read" and record["project"] == PROJECT and
                  record["operation_digest"] == history.binding() and
                  record["approval_ref"] == approval["sequence"] and
                  record["before_revision"] == record["after_revision"] == 1 and
                  record["classification"] == CLASS and record["external_effect"] is False and
                  record["before_size"] == record["after_size"] == len(BODIES[index]) and
                  record["before_digest"] == record["content_digest"] == pin(BODIES[index]))
        facts = check_material(result, index, task, baseline)
        if case == "clean":
            accepted.append(facts)
        else:
            check(accepted[index] == facts and bodies == [index])
            check([call.args[0].raw for call in renders.call_args_list] == [BODIES[index], original])
            traced.append(dict(line=index+67, metadata_queries=check_queries(traces),
                               selected_content=1, unselected_content=0))
        no_delivery(lane.prepare(task), "HOLD")
        check(len(broker.fixture_effects()) == 3)

    cases = ("unrelated", "two_matches", "conflict", "ambiguous", "lost_read", "other_principal", "same_revision",
             "other_spans", "wrong_ticket", "regrant", "stop", "fence", "expired", "new_revision",
             "changed_registration", "missing_source", "source_revision", "source_class", "source_digest",
             "late_revoke", "late_metadata", "unknown_result", "returned_bytes", "receipt")
    for case in ("clean", "instrumented", *cases):
        for index in range(2 if case in ("clean", "instrumented") else 1):
            with TemporaryDirectory(dir=work) as tmp, ExitStack() as stack:
                auth = state.FixtureAuthority()
                auth.set_grant(actor, read=True, write=True)
                db = stack.enter_context(closing(state.State(Path(tmp) / "state.db", auth, create=True)))
                exercise(db, auth, stack, case, index)
    verify(install, work, commit, bundle)
    return dict(status="INSTALLED_W10_TASK_REUSE_PASS", candidate_commit=commit,
                bundle_sha256=bundle, linux_nonroot=True if os.name == "posix" else None,
                task=TASK, clean=accepted, instrumented=traced, negative_cases=rejected,
                physical_io="NOT_MEASURED", formal_acceptance=False)


if __name__ == "__main__":
    try:
        _, directory, scratch, commit, bundle = sys.argv
        output = io.StringIO()
        with redirect_stderr(output), redirect_stdout(output):
            report = run(Path(directory).resolve(strict=True), Path(scratch).resolve(strict=True),
                         commit, bundle)
        check(not output.getvalue())
    except Exception as exc:
        tb = exc.__traceback__
        while tb.tb_next and tb.tb_next.tb_frame.f_code.co_filename == __file__:
            tb = tb.tb_next
        print(json.dumps(dict(status="INSTALLED_W10_TASK_REUSE_HOLD",
                              error_kind=type(exc).__name__, witness_line=tb.tb_lineno)))
        raise SystemExit(2)
    print(json.dumps(report, sort_keys=True))
