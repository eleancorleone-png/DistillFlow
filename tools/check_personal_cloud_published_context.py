"""025/031 installed SDK witness; known synthetic fixtures only, never a dispatch.

The parent checks the package pin and ordinary user. Here compare a fresh,
independently parsed result with both the public original and W06; observe
the installed read path and inject vetoes, never supply an assembled payload.
"""
from base64 import b64decode
from contextlib import closing, redirect_stderr, redirect_stdout
from dataclasses import replace
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

TASK = "fixture-review-note"
RAW = b"Goal: Review the public note.\nRequirement: Keep 42 unchanged.\n"
BODY = b"public synthetic memory"
NOTE = "fixture-note"
PURPOSE = "fixture-review"
FIELD = "/context/published_note"
LABEL = "distillflow-personal-cloud@0.67.0"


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


def observe_final_066(canonical, item, observed, *, disagree=False):
    """Witness only the existing delivery encoder, not expected encoding."""
    raw = canonical(item)
    if type(item) is dict and item.get("profile") == "DF-W08-CONTEXT/1":
        if disagree:
            raw = encode(dict(item, task_utf8=item["task_utf8"] + " "))
        observed.append(raw)
    return raw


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


def check_intent(ir):
    check(ir["task_id"] == TASK and ir["source_sha256"] == pin(RAW))
    check([row["role"] for row in ir["records"]] == ["goal", "confirmed"])
    for row in ir["records"]:
        (start, end), = row["ranges"]
        check(RAW[start:end] == row["text"].encode())
    atoms = {}
    for atom in ir["protected_spans"]:
        fragment = RAW[atom["start"]:atom["end"]]
        check(fragment and pin(fragment) == atom["sha256"] and
              b64decode(atom["bytes_b64"], validate=True) == fragment)
        atoms[atom["kind"]] = fragment
    check(atoms == {"number": b"42", "goal": b"Review the public note.",
                    "confirmed": b"Keep 42 unchanged."} and ir["ambiguities"] == [])


def run(install, work, commit, bundle):
    verify(install, work, commit, bundle)
    sys.path.insert(0, str(install))
    from distillflow import fixture_published_context as sdk
    from distillflow import fixture_shared_memory_restart as keeper
    from distillflow import intent, turn_reuse as turn
    from distillflow.contracts import Command
    from distillflow.control import FixturePolicy, Operation
    from distillflow.fixture_shared_memory import FixtureSharedMemory, PublicationDenied
    from distillflow.state import FixtureAuthority, Session, State

    alice = Session("fixture-alice", "fixture-p1")
    bob = Session("fixture-bob", "fixture-p2")
    baseline = intent.render_intent(intent.Source.capture(TASK, RAW), representation="json")
    check(baseline.mode == "json" and baseline.payload == sdk.prepare_task())
    check_intent(parse(baseline.payload))
    check(sdk.prepare_task(reader=None) is None)
    evidence = {}
    denied = []

    def packet(payload, db, pub, op, approval):
        result = parse(payload)
        check(set(result) == {"profile", "task_utf8", "intent", "source", "context", "preparation"})
        check(result["profile"] == "DF-W08-CONTEXT/1" and result["task_utf8"].encode() == RAW)
        check(encode(result["intent"]) == baseline.payload)
        check_intent(result["intent"])
        check(set(result["context"]) == {"published_note"} and payload.count(BODY) == 1)
        actual = result["context"]["published_note"].encode()
        binding = result["source"]["binding_id"]
        check(re.fullmatch("[0-9a-f]{32}", binding))
        expected = dict(publisher=alice.principal_id, project=alice.project_id,
                        lineage=db.lineage, generation=db.generation, revision=db.revision(alice),
                        artifact_id=NOTE, source="fixture-w08", classification="synthetic_exportable",
                        sha256=pin(BODY), span=[0, len(BODY)], purpose=PURPOSE, route="ref",
                        publication_epoch=pub.epoch, acl_epoch=pub.acl_epoch,
                        recipient=bob.principal_id, recipient_project=bob.project_id, task=TASK,
                        task_revision=1, task_sha256=pin(RAW), field=FIELD, binding_id=binding)
        if pub.deadline_ns is not None:
            expected["deadline_ns"] = pub.deadline_ns
        check(encode(result["source"]) == encode(expected))
        scope_pin = pin(encode(expected))
        check(op == Operation(bob, TASK, 1, "read", NOTE + ":" + scope_pin,
                              db.revision(alice), "synthetic_exportable", destination=FIELD,
                              expected_digest=pin(BODY)))
        check(encode(result["preparation"]) == encode(dict(
            operation_sha256=op.binding(), approval_ref=approval["sequence"], dispatched=False)))
        check(actual == BODY)
        return result, expected, scope_pin, actual

    def finite(db, policy):
        from time import monotonic_ns
        from distillflow import control, fixture_shared_memory as shared

        second = 1_000_000_000
        routes = ("ref", "cache", "index", "restore")
        check(set(shared.ROUTES) == set(routes))
        check(policy.authority.permits(bob, "read") and not policy.authority.permits(bob, "write"))

        def deny(fn, *args, **kwargs):
            try:
                fn(*args, **kwargs)
            except PublicationDenied as exc:
                check(str(exc) == "FIXTURE_PUBLICATION_UNAVAILABLE")
                return
            raise AssertionError("finite publication unexpectedly returned")

        def issue(memory, seconds, epoch=0):
            return memory.publish(alice, artifact_id=NOTE, recipient=bob, purpose=PURPOSE,
                                  source_sha256=pin(BODY), expected_epoch=epoch,
                                  lifetime_ns=seconds * second)

        def references(memory, pub):
            refs = {}
            for route in routes:
                ref = memory.derive(bob, pub, purpose=PURPOSE, route=route)
                check(ref.publication is pub and ref.route == route)
                check(memory.consume(bob, ref, purpose=PURPOSE, route=route) == BODY)
                refs[route] = ref
            return refs

        def stale(memory, pub, refs):
            for route, ref in refs.items():
                deny(memory.consume, bob, ref, purpose=PURPOSE, route=route)
                deny(memory.derive, bob, pub, purpose=PURPOSE, route=route)
            deny(sdk.bind_publication, memory, pub, policy)

        def approved(pub, reader, ttl=30):
            op = reader.operation
            ticket = policy.approve(op, owner_scope_ref="fixture-031-read", ttl_seconds=ttl)
            receipt = policy.authority.fixture_audit()[-1]
            check(receipt["outcome"] == "approved_fixture" and receipt["operation_digest"] == op.binding()
                  and policy._check_ticket(op, ticket) == receipt["sequence"])
            return dict(reader=reader, operation=op, publication=pub, ticket=ticket), receipt

        def success(pub, reader):
            args, receipt = approved(pub, reader)
            payload = sdk.prepare_task(**args)
            packet(payload, db, pub, reader.operation, receipt)
            check(sdk.prepare_task(**args) is None)
            return payload

        # No mocks or clock overrides on the real finite read and revoke/reissue.
        memory = FixtureSharedMemory(db, publisher=alice)
        start = monotonic_ns()
        pub = issue(memory, 60)
        check(type(pub.deadline_ns) is int and start <= pub.deadline_ns - 60 * second <= monotonic_ns())
        refs = references(memory, pub)
        reader = sdk.bind_publication(memory, pub, policy)
        raw = success(pub, reader)
        check(monotonic_ns() < pub.deadline_ns)
        check(memory.revoke(alice, artifact_id=NOTE, expected_epoch=1) == 2)
        again = issue(memory, 60, 2)
        check(again.epoch == 3 and again.deadline_ns is not None)
        stale(memory, pub, refs)
        check(sdk.prepare_task(**approved(pub, reader)[0]) is None)
        references(memory, again)
        success(again, sdk.bind_publication(memory, again, policy))
        check(monotonic_ns() < pub.deadline_ns)
        evidence["finite_uninstrumented"] = dict(bytes=len(raw), sha256=pin(raw),
                                                  epochs=[1, 2, 3], routes=routes)

        # Both module clocks follow the same simulated timeline. Move just one
        # deadline into reach; the non-expiring permission stays independently usable.
        def boundary(who, phase):
            now = 100 * second
            edge = 110 * second
            publication_first = who == "publication"
            duration, ttl = (10, 30) if publication_first else (30, 10)
            memory = FixtureSharedMemory(db, publisher=alice)
            with patch.object(shared, "monotonic_ns", lambda: now), \
                 patch.object(control, "monotonic", lambda: now / second):
                pub = issue(memory, duration)
                check(pub.deadline_ns == (100 + duration) * second)
                reader = sdk.bind_publication(memory, pub, policy)
                args, _ = approved(pub, reader, ttl)
                check(policy._tickets[args["ticket"]][2] == 100 + ttl)
                if publication_first and phase == "before":
                    touched = []
                    with patch.object(db, "backup_project", wraps=db.backup_project) as backup:
                        deny(keeper.seal, memory, alice, pub, current=lambda: touched.append("current"),
                             retain=touched.append)
                    check(not touched and not backup.called and not memory._restart_required
                          and not memory._restart_fenced)
                    evidence["finite_seal"] = "DENIED_BEFORE_BACKUP_ENROLMENT_OR_KEEPER"

                now = edge - 1
                refs = references(memory, pub)
                rebound = sdk.bind_publication(memory, pub, policy)
                success(pub, rebound)
                check(policy._check_ticket(reader.operation, args["ticket"]) > 0)
                events = []
                read, encode_context = db.read_artifact, sdk.canonical

                def observe_read(*a, **kw):
                    nonlocal now
                    raw = read(*a, **kw)
                    events.append("read" if raw == BODY else "wrong")
                    if (phase, len(events)) in (("derive", 1), ("consume", 2)):
                        now = edge
                    return raw

                def assemble(item):
                    nonlocal now
                    encoded = encode_context(item)
                    if isinstance(item, dict) and item.get("profile") == "DF-W08-CONTEXT/1":
                        events.append("assembly")
                        if phase == "assembly":
                            now = edge
                    return encoded

                if phase == "before":
                    now = edge
                delivered = []

                def observe(name, fn):
                    def call(*a, **kw):
                        result = fn(*a, **kw)
                        delivered.append(name)
                        return result
                    return call

                with patch.object(db, "read_artifact", observe_read), \
                     patch.object(sdk, "canonical", assemble), \
                     patch.object(memory, "derive", observe("ref", memory.derive)), \
                     patch.object(memory, "consume", observe("data", memory.consume)):
                    check(sdk.prepare_task(**args) is None)
                expected = {"before": ([], []), "derive": (["read"], []),
                            "consume": (["read", "read"], ["ref"]),
                            "assembly": (["read", "read", "assembly"], ["ref", "data"])}
                check(now == edge and (events, delivered) == expected[phase])
                check(policy.authority.permits(bob, "read"))
                if publication_first:
                    stale(memory, pub, refs)
                    for handle in (reader, rebound):
                        fresh, _ = approved(pub, handle)
                        check(sdk.prepare_task(**fresh) is None)
                else:
                    check(edge < pub.deadline_ns)
                    references(memory, pub)
                    success(pub, reader)
                return events.count("read")

        evidence["finite_injected_reads_before_denial"] = {
            who: {phase: boundary(who, phase) for phase in ("before", "derive", "consume", "assembly")}
            for who in ("publication", "ticket")}
        evidence["finite_checked"] = "W08_LIVE_VALIDITY_031"

        def delivery_066(limited):
            memory = FixtureSharedMemory(db, publisher=alice)
            pub = (issue(memory, 60) if limited else
                   memory.publish(alice, artifact_id=NOTE, recipient=bob, purpose=PURPOSE,
                                  source_sha256=pin(BODY), expected_epoch=0))
            reader = sdk.bind_publication(memory, pub, policy)
            args, _ = approved(pub, reader)
            encoded, selected_loads = [], []
            emit, read = sdk.canonical, turn.TurnStore.read

            def observe_read(store, scope, sources, requests, *, authorize, load):
                def observed_load(*pos):
                    raw = load(*pos)
                    selected_loads.append(raw)
                    return raw
                return read(store, scope, sources, requests, authorize=authorize, load=observed_load)

            with patch.object(sdk, "canonical", lambda item:
                              observe_final_066(emit, item, encoded, disagree=True)), \
                 patch.object(turn.TurnStore, "read", observe_read), \
                 patch.object(policy, "_consume", wraps=policy._consume) as consumed:
                check(sdk.prepare_task(**args) is None)
            check(len(encoded) == 1 and parse(encoded[0])["task_utf8"] == RAW.decode() + " "
                  and selected_loads == [BODY] and consumed.call_count == 1
                  and args["ticket"] not in policy._tickets)
            return "WHOLLY_WITHHELD"

        evidence["delivery_binding_066"] = dict(
            finite_encoding=delivery_066(True), unlimited_encoding=delivery_066(False),
            old_assembly_expiry_controls_retained=True, selected_loads_per_case=1,
            consumed_tickets_per_case=1, physical_reads_not_counted=True)

    def exercise(case, db, authority):
        policy = FixturePolicy(authority)
        policy.set_task(bob, TASK, 1)
        db.create_project(alice)
        data = BODY if case != "non_allowlisted" else BODY.upper()
        artifact = NOTE if case != "same_bytes_other_source" else "fixture-other"
        db.submit(alice, Command("1", artifact, alice.principal_id, alice.project_id,
                                 str(db.revision(alice)), "put_artifact", {
                                     "id": artifact, "bytes_hex": data.hex(),
                                     "content_type": "text/plain", "source": "fixture-w08",
                                     "retention_class": "synthetic_exportable"}))
        memory = FixtureSharedMemory(db, publisher=alice)

        if case == "positive":
            finite(db, policy)

        def publish(target, epoch=0):
            return target.publish(alice, artifact_id=artifact, recipient=bob,
                                  purpose=PURPOSE if case != "wrong_purpose" else "fixture-other",
                                  source_sha256=pin(data), expected_epoch=epoch)

        pub = publish(memory)
        if case in ("non_allowlisted", "same_bytes_other_source", "wrong_purpose"):
            try:
                sdk.bind_publication(memory, pub, policy)
            except PublicationDenied as exc:
                check(str(exc) == "FIXTURE_PUBLICATION_UNAVAILABLE")
                return
            raise AssertionError("ineligible publication")
        reader = sdk.bind_publication(memory, pub, policy)
        op = reader.operation
        token = policy.approve(op, owner_scope_ref="fixture-025-read")
        approval = authority.fixture_audit()[-1]
        check(approval["outcome"] == "approved_fixture" and approval["operation_digest"] == op.binding())
        selected = dict(reader=reader, ticket=token, operation=op, publication=pub)
        if case == "other_instance":
            second = publish(FixtureSharedMemory(db, publisher=alice))
            check(pub == second and pub is not second)
            selected["publication"] = second
        elif case == "wrong_task":
            selected["operation"] = replace(op, task="fixture-other")
        elif case == "wrong_field":
            selected["operation"] = replace(op, destination="/task_utf8")
        elif case == "wrong_version":
            selected["operation"] = replace(op, expected_revision=op.expected_revision + 1)
        elif case == "acl_loss":
            authority.set_grant(bob)
        elif case == "republished":
            check(memory.revoke(alice, artifact_id=NOTE, expected_epoch=pub.epoch) == 2)
            check(publish(memory, 2).epoch == 3)
        elif case in ("enrolled", "unknown"):
            held = []
            current = lambda: held[-1] if held else None
            keeper.seal(memory, alice, pub, current=current, retain=held.append)
            if case == "unknown":
                def lost_ack(value):
                    held.append(value)
                    raise RuntimeError("synthetic lost acknowledgement")
                try:
                    keeper.revoke(memory, alice, pub, current=current, retain=lost_ack)
                except PublicationDenied:
                    pass
                check(current()["status"] == "UNKNOWN")

        consumes, reads, loads, renders, injected = [], [], [], [], []
        consume = memory.consume
        read = turn.TurnStore.read
        render = intent.render_intent
        canonical = sdk.canonical

        def observe_consume(actor, reference, *, purpose, route):
            if case == "consume_denied":
                injected.append(case)
                raise PublicationDenied("FIXTURE_PUBLICATION_UNAVAILABLE")
            raw = consume(actor, reference, purpose=purpose, route=route)
            consumes.append((actor, reference.publication is pub, purpose, route, raw))
            if case == "consume_substitution":
                injected.append(case)
                return raw.upper()
            return raw

        def observe_read(store, scope, sources, requests, *, authorize, load):
            def observed_load(label, src, start, end):
                raw = load(label, src, start, end)
                loads.append((label, src, start, end, raw))
                return raw
            rows = read(store, scope, sources, requests, authorize=authorize, load=observed_load)
            reads.append((scope, rows))
            if case == "range_substitution":
                injected.append(case)
                return (replace(rows[0], data=BODY.upper()),)
            if case == "range_offset":
                injected.append(case)
                return (replace(rows[0], start=1),)
            return rows

        def observe_encoding(item):
            encoded = canonical(item)
            if isinstance(item, dict) and item.get("profile") == "DF-W08-CONTEXT/1":
                if case == "revoke_after_assembly":
                    injected.append(memory.revoke(alice, artifact_id=NOTE, expected_epoch=pub.epoch))
                if case == "stop_after_assembly":
                    policy.stop(bob, TASK)
                    injected.append(case)
            return encoded

        def observe_render(source, **kwargs):
            rendered = render(source, **kwargs)
            renders.append((source.raw, rendered.payload))
            return rendered

        with patch.object(memory, "derive", wraps=memory.derive) as derived, \
             patch.object(memory, "consume", observe_consume), \
             patch.object(turn.TurnStore, "read", observe_read), \
             patch.object(sdk, "canonical", observe_encoding), \
             patch.object(intent, "render_intent", observe_render):
            payload = sdk.prepare_task(**selected)
        if case != "positive":
            check(payload is None)
            if case == "revoke_after_assembly":
                check(injected == [2])
            elif case in ("consume_denied", "consume_substitution", "range_substitution",
                          "range_offset", "stop_after_assembly"):
                check(injected and set(injected) == {case})
            return

        result, expected, scope_pin, actual = packet(payload, db, pub, op, approval)
        check((RAW, baseline.payload) in renders)
        check(derived.called and consumes and all(event == (bob, True, PURPOSE, "ref", BODY)
                                                  for event in consumes))
        check(loads == [(NOTE, turn.Source(pin(BODY), len(BODY)), 0, len(BODY), BODY)])
        check(reads == [(turn.Scope(bob.project_id, TASK, bob.principal_id, scope_pin),
                         (turn.Slice(NOTE, 0, len(BODY), BODY, 0, len(BODY)),))])
        check(actual == consumes[0][-1] == loads[0][-1] == reads[0][1][0].data == BODY)
        check(not authority.permits(bob, "write") and db.read_artifact(alice, NOTE) == actual)
        check(reader.prepare(token, operation=op, publication=pub) is None)
        check(sdk.prepare_task(**dict(selected, ticket=payload)) is None)
        check(sdk.prepare_task() == baseline.payload)
        # Confirm that success also holds without instrumentation.
        fresh = policy.approve(op, owner_scope_ref="fixture-025-second-read")
        again = parse(reader.prepare(fresh, operation=op, publication=pub))
        check(again["preparation"]["approval_ref"] != approval["sequence"])
        check(again["preparation"]["dispatched"] is False)
        for field in set(result) - {"preparation"}:
            check(encode(again[field]) == encode(result[field]))
        evidence.update(context_bytes=len(payload), context_sha256=pin(payload),
                        note_sha256=pin(actual), span=expected["span"], data_field=FIELD,
                        baseline_ir_sha256=pin(baseline.payload), task_sha256=pin(RAW),
                        derive_calls=derived.call_count, consume_calls=len(consumes),
                        loaded_bytes=len(actual), reused_bytes=0, dispatched=False,
                        uninstrumented_read_matches=True,
                        ticket_replay_denied=True, output_as_ticket_denied=True)

    for case in ("positive", "same_bytes_other_source", "non_allowlisted", "wrong_purpose",
                 "other_instance", "wrong_task", "wrong_field", "wrong_version", "acl_loss",
                 "republished", "enrolled", "unknown", "consume_denied", "consume_substitution",
                 "range_substitution", "range_offset", "revoke_after_assembly", "stop_after_assembly"):
        with TemporaryDirectory(dir=work) as root:
            auth = FixtureAuthority()
            auth.set_grant(alice, read=True, write=True, export=True, backup=True)
            auth.set_grant(bob, read=True)
            with closing(State(Path(root) / "source.db", auth, create=True)) as db:
                exercise(case, db, auth)
        if case != "positive":
            denied.append(case)
    verify(install, work, commit, bundle)
    return dict(status="INSTALLED_W08_PUBLISHED_CONTEXT_PASS", candidate_commit=commit,
                bundle_sha256=bundle, linux_nonroot=(os.name == "posix"), denied=denied,
                formal_acceptance=False, **evidence)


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
        print(json.dumps(dict(status="INSTALLED_W08_PUBLISHED_CONTEXT_HOLD",
                              error_kind=type(exc).__name__, witness_line=tb.tb_lineno)))
        raise SystemExit(2)
    print(json.dumps(report, sort_keys=True))
