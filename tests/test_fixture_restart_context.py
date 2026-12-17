"""026 controller-side synthetic tests. Installed checks exercise fresh PIDs."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import control, fixture_published_context as pc
from distillflow import fixture_restart_context as sdk, fixture_shared_memory_restart as rt
from distillflow.contracts import Command
from distillflow.fixture_shared_memory import FixtureSharedMemory, PublicationDenied
from distillflow.state import FixtureAuthority, Session, State, canonical, digest


class RestartContext(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Session("fixture-alice", "fixture-p1")
        self.q = Session("fixture-bob", "fixture-p2")
        self.db = State(Path(tmp.name) / "source.db", self.authority(), create=True)
        self.addCleanup(self.db.close)
        self.db.create_project(self.p)
        self.body = b"public synthetic memory"
        self.db.submit(self.p, Command(
            "1", "fixture-note", self.p.principal_id, self.p.project_id, "0", "put_artifact",
            dict(id="fixture-note", bytes_hex=self.body.hex(), content_type="text/plain",
                 source="fixture-w08", retention_class="synthetic_exportable")))
        self.memory = FixtureSharedMemory(self.db, publisher=self.p)
        self.pub = self.memory.publish(
            self.p, artifact_id="fixture-note", source_sha256=digest(self.body),
            recipient=self.q, purpose="fixture-review", expected_epoch=0)
        self.held = []
        self.archive = rt.seal(self.memory, self.p, self.pub,
                               current=self.current, retain=self.held.append)
        self.auth = self.authority()
        self.policy = control.FixturePolicy(self.auth)
        self.policy.set_task(self.q, pc.TASK_ID, 1)

    def authority(self, **extra):
        a = FixtureAuthority()
        a.set_grant(self.p, read=True, write=True, export=True, backup=True)
        a.set_grant(self.q, read=True, **extra)
        return a

    def current(self):
        return self.held[-1] if self.held else None

    def bind(self):
        return sdk.bind_restart(self.archive, self.policy, current=self.current)

    def approve(self, reader):
        return self.policy.approve(reader.operation, owner_scope_ref="fixture-review")

    def test_fresh_controller_bindings_and_single_use(self):
        first, second = self.bind(), self.bind()
        token = self.approve(first)
        self.assertNotEqual(first.operation.binding(), second.operation.binding())
        self.assertIsNone(second.prepare(token, operation=second.operation))
        self.assertIsNone(first.prepare(token, operation=replace(first.operation)))
        with patch.object(rt, "preview_backup", wraps=rt.preview_backup) as preview:
            raw = first.prepare(token, operation=first.operation)
        self.assertGreaterEqual(preview.call_count, 2)
        result = json.loads(raw)
        self.assertEqual(result["context"], {"published_note": self.body.decode()})
        source = result["source"]
        self.assertEqual(source["backup_sha256"], digest(canonical(self.archive["backup"])))
        self.assertEqual(first.operation.resource, "fixture-note:" + digest(canonical(source)))
        self.assertIsNone(first.prepare(token, operation=first.operation))
        self.assertIsNone(first.prepare(raw, operation=first.operation))
        self.assertIsNone(pc.prepare_task(reader=first, ticket=self.approve(first),
                                          operation=first.operation, publication=self.pub))

    def test_no_default_task_no_extra_grants_no_provider_leaks(self):
        missing = control.FixturePolicy(self.auth)
        powerful = control.FixturePolicy(self.authority(export=True))
        powerful.set_task(self.q, pc.TASK_ID, 1)

        def broken():
            raise OSError("private controller details")

        for policy, provider in ((missing, self.current), (powerful, self.current),
                                 (self.policy, None), (self.policy, broken)):
            with self.assertRaises(PublicationDenied) as denial:
                sdk.bind_restart(self.archive, policy, current=provider)
            self.assertEqual(str(denial.exception), "FIXTURE_PUBLICATION_UNAVAILABLE")
            self.assertIsNone(denial.exception.__context__)

    def test_matched_hashes_still_require_a_w02_valid_snapshot(self):
        # Even an internally re-pinned malformed synthetic manifest is not
        # a valid project revision: W02 must still verify command coverage.
        backup = self.archive["backup"]
        backup["manifest"]["project_revision"] += 1
        pin = digest(canonical(backup))
        self.archive["binding"]["backup_sha256"] = pin
        self.current()["binding"]["backup_sha256"] = pin
        r = self.bind()
        with patch.object(rt, "preview_backup", wraps=rt.preview_backup) as preview:
            self.assertIsNone(r.prepare(self.approve(r), operation=r.operation))
            preview.assert_called_once()

    def test_escrow_change_after_binding_denies_before_preview(self):
        r = self.bind()
        old = deepcopy(self.current())
        token = self.approve(r)
        rt.revoke(self.memory, self.p, self.pub, current=self.current, retain=self.held.append)
        self.assertEqual((old["status"], self.current()["status"]), ("ACTIVE", "REVOKED"))
        with patch.object(rt, "preview_backup") as preview:
            self.assertIsNone(r.prepare(token, operation=r.operation))
            preview.assert_not_called()
        self.assertNotIn(token, self.policy._tickets)

    def test_task_or_grant_change_before_read(self):
        r = self.bind()
        token = self.approve(r)
        self.policy.set_task(self.q, pc.TASK_ID, 2)
        self.assertIsNone(r.prepare(token, operation=r.operation))
        self.policy = control.FixturePolicy(self.auth)
        self.policy.set_task(self.q, pc.TASK_ID, 1)
        r = self.bind()
        token = self.approve(r)
        self.auth.set_grant(self.q, read=True)
        self.assertIsNone(r.prepare(token, operation=r.operation))

    def test_final_keeper_read_is_inside_ttl(self):
        now = [100.0]
        assembled, delayed = [], []
        encode = pc.canonical

        def record(value):
            data = encode(value)
            if isinstance(value, dict) and value.get("profile") == "DF-W08-CONTEXT/1":
                assembled.append(True)
            return data

        def slow():
            if assembled:
                now[0] += 61
                delayed.append(True)
            return self.current()

        r = sdk.bind_restart(self.archive, self.policy, current=slow)
        with patch.object(control, "monotonic", side_effect=lambda: now[0]), \
             patch.object(pc, "canonical", side_effect=record):
            self.assertIsNone(r.prepare(self.approve(r), operation=r.operation))
        self.assertEqual(delayed, [True])

    def test_serialization_substitution_is_not_delivered(self):
        r = self.bind()
        token = self.approve(r)
        encode = pc.canonical
        changed = []

        def substitute(value):
            data = encode(value)
            if isinstance(value, dict) and value.get("profile") == "DF-W08-CONTEXT/1":
                changed.append(True)
                return data.replace(self.body, self.body.upper())
            return data

        with patch.object(pc, "canonical", side_effect=substitute):
            self.assertIsNone(r.prepare(token, operation=r.operation))
        self.assertEqual(changed, [True])

    def test_composition_substitution_is_not_delivered(self):
        r = self.bind()
        assemble = pc._context

        def extra_field(result):
            result["extra"] = "fixture-extra"

        def prepare_as_sent(result):
            result["preparation"]["dispatched"] = 0  # False is not an integer on the wire.

        cases = (
            extra_field,
            lambda result: result["context"].update(published_note="old note"),
            lambda result: result.update(task_utf8="different task"),
            lambda result: result["intent"]["protected_spans"].clear(),
            lambda result: result["source"]["span"].__setitem__(1, 22),
            lambda result: result["preparation"].update(approval_ref=999),
            prepare_as_sent,
        )
        for corrupt in cases:
            with self.subTest(corrupt=corrupt):
                def bad(*args, **kwargs):
                    result = assemble(*args, **kwargs)
                    corrupt(result)
                    return result

                token = self.approve(r)
                with patch.object(pc, "_context", side_effect=bad) as observed:
                    self.assertIsNone(r.prepare(token, operation=r.operation))
                    observed.assert_called_once()
                self.assertNotIn(token, self.policy._tickets)
        # In-place edits to the assembled provenance don't taint the binding.
        self.assertIsInstance(r.prepare(self.approve(r), operation=r.operation), bytes)
