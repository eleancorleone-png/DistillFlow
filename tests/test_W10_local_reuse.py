"""W10 reuses public early W06 input and W03 tickets; no external access."""
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from distillflow import research
from distillflow.control import Operation
from distillflow.execution import SyntheticBroker
from distillflow.intent import Rendering
from distillflow.state import FixtureAuthority, Session, digest


# Exact bytes at 963685e:tests/test_W06.py, test_clarification_and_literal_near_misses.
RAW = b"Goal: run\nRequirement: Do not save backups"


def assemble(*, raw=RAW):
    actor = Session("fixture-reviewer", research.PIN.project_id)
    authority = FixtureAuthority()
    authority.set_grant(actor, read=True, write=True)
    broker = SyntheticBroker(authority)
    pin = research.PIN
    broker.policy.set_task(actor, pin.scope, 1)
    setup_write = Operation(actor, pin.scope, 1, "write", pin.resource, 0, pin.classification,
                            payload=raw, expected_digest=digest(b""))
    broker.perform(setup_write, broker.policy.approve(setup_write, owner_scope_ref="fixture:seed"))
    read = Operation(actor, pin.scope, 1, "read", pin.resource, pin.version, pin.classification,
                     expected_digest=pin.content_sha256)
    return authority, broker, read


class W10LocalReuse(unittest.TestCase):
    def review(self, broker, read, *, ticket=None, **kw):
        return research.review_local_asset(kw.get("key", research.LOCAL_MEMORY_KEY), broker=broker,
                                          operation=read, ticket=ticket,
                                          expected_pin=kw.get("pin", research.PIN))

    def allow(self, broker, read):
        return broker.policy.approve(read, owner_scope_ref="fixture:read")

    def test_actual_w03_read_and_w06_render_reuse_historical_asset_deterministically(self):
        out = []
        for _ in range(2):
            authority, broker, read = assemble()
            receipt = self.review(broker, read, ticket=self.allow(broker, read))
            self.assertEqual(receipt["status"], "LOCAL_ASSET_REUSED")
            self.assertEqual(receipt["content_sha256"], digest(RAW))
            self.assertEqual(receipt["operation_sha256"], read.binding())
            self.assertEqual(receipt["source"]["history_commit"], "963685eecf5599109d6c8837c550fdc153bff5fc")
            self.assertFalse(receipt["formal_acceptance"])
            event = next(r for r in authority.fixture_audit() if r["sequence"] == receipt["read_receipt_ref"])
            self.assertEqual((event["action"], event["outcome"], event["content_digest"]),
                             ("read", "allowed_synthetic", digest(RAW)))
            self.assertEqual([effect["action"] for effect in broker.fixture_effects()], ["write", "read"])
            records = json.loads(receipt["candidate"])["records"]
            self.assertEqual([(r["role"], r["text"]) for r in records],
                             [("goal", "run"), ("confirmed", "Do not save backups")])
            self.assertEqual(receipt["output_sha256"], digest(receipt["candidate"].encode()))
            out.append(receipt["output_sha256"])
        self.assertEqual(out[0], out[1])

    def test_wrong_key_pin_operation_and_nonfixture_interface_never_start_read(self):
        _, broker, read = assemble()
        ticket = self.allow(broker, read)
        pin = research.PIN
        cases = (
            (broker, read, {"key": "fixture-unknown"}),
            (broker, read, {"pin": replace(pin, history_commit="0"*40)}),
            (broker, read, {"pin": replace(pin, version=True)}),
            (broker, replace(read, action="write"), {}),
            (broker, replace(read, expected_revision=0), {}),
            (broker, replace(read, expected_digest="0"*64), {}),
            (broker, replace(read, classification="synthetic_exportable"), {}),
            (broker, replace(read, resource="fixtures/other.txt"), {}),
            (broker, replace(read, task="fixture-other"), {}),
            (broker, replace(read, session=replace(read.session, project_id="fixture-other")), {}),
            (object(), read, {}),
        )
        for value, op, kwargs in cases:
            result = self.review(value, op, ticket=ticket, **kwargs)
            self.assertEqual(result["read_observation"], "NO_READ_REQUESTED")
            self.assertNotIn("candidate", result)
        self.assertEqual(len(broker.fixture_effects()), 1)
        self.assertEqual(self.review(broker, read, ticket=ticket)["status"], "LOCAL_ASSET_REUSED")

    def test_revoked_expired_and_consumed_ticket_fail_without_extra_read(self):
        for variant in ("revoked", "expired", "consumed"):
            with self.subTest(variant=variant):
                authority, broker, read = assemble()
                if variant == "expired":
                    with patch("distillflow.control.monotonic", return_value=10):
                        ticket = broker.policy.approve(read, owner_scope_ref="fixture:exp", ttl_seconds=1)
                    with patch("distillflow.control.monotonic", return_value=11):
                        denied = self.review(broker, read, ticket=ticket)
                else:
                    ticket = self.allow(broker, read)
                    if variant == "revoked":
                        authority.set_grant(read.session, read=False)
                    else:
                        self.assertEqual(self.review(broker, read, ticket=ticket)["status"], "LOCAL_ASSET_REUSED")
                    denied = self.review(broker, read, ticket=ticket)
                self.assertEqual(denied["read_observation"], "NO_ACCEPTED_READ")
                self.assertNotIn("candidate", denied)
                self.assertEqual([r["action"] for r in broker.fixture_effects()].count("read"), int(variant=="consumed"))

    def test_drifted_virtual_bytes_denied_by_w03_not_replaced_by_expected_pin(self):
        _, broker, read = assemble(raw=RAW+b"!")
        denied = self.review(broker, read, ticket=self.allow(broker, read))
        self.assertEqual((denied["status"], denied["read_observation"]), ("HOLD", "NO_ACCEPTED_READ"))
        self.assertEqual(len(broker.fixture_effects()), 1)
        self.assertNotIn("candidate", denied)

    def test_render_hold_keeps_read_receipt_and_no_candidate(self):
        authority, broker, read = assemble()
        with patch.object(research, "render_intent",
                          return_value=Rendering("blocked", b"", "fixture-test", digest(RAW))):
            result = self.review(broker, read, ticket=self.allow(broker, read))
        self.assertEqual((result["status"], result["phase"], result["read_observation"]),
                         ("HOLD", "render", "RECORDED"))
        self.assertNotIn("candidate", result)
        self.assertNotIn("output_sha256", result)
        self.assertTrue(any(r["sequence"] == result["read_receipt_ref"] and r["action"] == "read"
                            for r in authority.fixture_audit()))

    def test_current_revocation_during_render_prevents_using_candidate(self):
        authority, broker, read = assemble()
        original = research.render_intent
        def revoke_after_render(*a, **kw):
            rendered = original(*a, **kw)
            authority.set_grant(read.session, read=False)
            return rendered
        with patch.object(research, "render_intent", side_effect=revoke_after_render):
            denied = self.review(broker, read, ticket=self.allow(broker, read))
        self.assertEqual((denied["status"], denied["read_observation"], denied["reason"]),
                         ("HOLD", "RECORDED", "AUTHORITY_CHANGED"))
        self.assertNotIn("candidate", denied)
        self.assertEqual(len(broker.fixture_effects()), 2)
