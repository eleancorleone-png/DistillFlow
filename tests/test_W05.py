from dataclasses import asdict, replace
import json
import unittest
from unittest.mock import patch

from distillflow.channels import (
    AdapterCapability, Qualification, RouteApproval, RouteRequest,
    SyntheticEndpoint, SyntheticRoute, map_retry,
)
from distillflow.contracts import SyntheticRequest, SyntheticResult


LINE_BOUNDARIES = (
    "\n", "\r", "\r\n", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029",
)


def endpoint(channel, units=2, *, status="supported_and_authorized", available=True,
             outcome="echo", **capability_fields):
    fields = dict(
        channel_id=channel, model_id="fixture-model", model_version="1",
        adapter_version="1", price_version="tariff-1", attempt_units=units,
        max_input_chars=32, capabilities=("text_echo", "multiline_text"),
    )
    fields.update(capability_fields)
    cap = AdapterCapability(**fields)
    qualification = (Qualification(cap.binding(), status, "fixture:qualification-" + channel, 5, 20)
                     if status is not None else None)
    return SyntheticEndpoint(cap, qualification, available, outcome)


def request(text="fixture text", **fields):
    values = dict(project_id="p", task_id="task", task_revision="2", budget_units=12,
                  fixture=SyntheticRequest("1", "sample", text))
    values.update(fields)
    return RouteRequest(**values)


def approval(req, *endpoints, ref="fixture:approval-1", limit=12, **fields):
    values = dict(
        approval_ref=ref, request_binding=req.binding(), limit_units=limit,
        adapter_bindings=tuple(item.capability.binding() for item in endpoints),
        valid_from=5, expires_at=20, policy_revision=SyntheticRoute.POLICY_REVISION,
    )
    values.update(fields)
    return RouteApproval(**values)


class W05ChannelsTests(unittest.TestCase):
    def test_auto_selection_filters_before_price_and_receipt_roundtrips(self):
        req = request()
        selected = endpoint("eligible", 5)
        costly = endpoint("costly", 8)
        denied = endpoint("denied", 0)
        unavailable = endpoint("unavailable", 1, available=False)
        unknown = endpoint("unknown", 0, status="unknown")
        unsupported = endpoint("unsupported", 0, status="unsupported")
        official = endpoint("official", 0, channel_kind="official")
        local = endpoint("local", 0, channel_kind="local")
        advanced = endpoint("advanced", 0, channel_kind="advanced")
        wrong_protocol = endpoint("protocol", 0, protocol_version="2")
        candidates = (unsupported, unknown, unavailable, selected, costly, denied,
                      official, local, advanced, wrong_protocol)
        grant = approval(req, *(item for item in candidates if item != denied))
        with patch.object(SyntheticEndpoint, "_evaluate", autospec=True,
                          return_value=(SyntheticResult(req.fixture.fixture_id, req.fixture.text),
                                        None)) as evaluate:
            result = SyntheticRoute(req, candidates).evaluate(grant, 9)
        evaluate.assert_called_once()
        self.assertIs(evaluate.call_args.args[0], selected)
        self.assertEqual(result.decision.selected_channel, "eligible")
        dispositions = {row.capability.channel_id: row.disposition for row in result.decision.candidates}
        self.assertEqual(dispositions, {
            "eligible": "eligible", "costly": "eligible", "unknown": "qualification_unknown",
            "unsupported": "qualification_unsupported", "denied": "approval_scope_denied",
            "unavailable": "channel_unavailable", "official": "unsupported_channel",
            "local": "unsupported_channel", "advanced": "unsupported_channel",
            "protocol": "unsupported_channel",
        })
        evidence = json.loads(json.dumps(asdict(result)))
        receipt = evidence["receipt"]
        self.assertEqual(receipt["evidence_kind"], "synthetic_only")
        self.assertEqual(receipt["result"]["evidence_kind"], "synthetic_only")
        self.assertEqual(receipt["approval_ref"], grant.approval_ref)
        self.assertEqual(receipt["decision_ref"], result.decision.reference())
        self.assertEqual(receipt["request_binding"], req.binding())
        self.assertEqual(receipt["policy_revision"], grant.policy_revision)
        self.assertEqual(receipt["capability"]["model_version"], "1")
        self.assertEqual(receipt["capability"]["price_version"], "tariff-1")
        self.assertEqual(receipt["qualification"]["adapter_binding"], selected.capability.binding())
        self.assertEqual(receipt["full_fixture_success_cost_units"], 5)

    def test_qualification_expiry_scope_and_version_changes_fail_closed(self):
        req = request()
        baseline = endpoint("route")
        for candidate, now, expected in (
            (replace(baseline, qualification=None), 9, "qualification_unknown"),
            (baseline, 4, "qualification_out_of_scope"),
            (baseline, 20, "qualification_out_of_scope"),
            (replace(baseline, qualification=replace(baseline.qualification, scope="live")), 9,
             "qualification_out_of_scope"),
            *((replace(baseline, capability=replace(baseline.capability, **changes)), 9,
               "qualification_out_of_scope") for changes in (
                {"model_version": "2"}, {"adapter_version": "2"}, {"price_version": "tariff-2"},
                {"attempt_units": 3}, {"max_input_chars": 33},
            )),
        ):
            with self.subTest(candidate=candidate, now=now):
                grant = approval(req, candidate, valid_from=0, expires_at=30)
                result = SyntheticRoute(req, (candidate,)).evaluate(grant, now, channel_id="route")
                self.assertEqual(result.decision.reason, expected)
                self.assertIsNone(result.receipt)

    def test_approval_binds_actual_request_policy_and_channel_version(self):
        req = request()
        old = endpoint("route")
        new = endpoint("route", adapter_version="2")
        for grant, now, expected in (
            (approval(request("other text"), new), 9, "approval_invalid"),
            (approval(replace(req, project_id="other"), new), 9, "approval_invalid"),
            (approval(replace(req, task_revision="3"), new), 9, "approval_invalid"),
            (approval(req, new, policy_revision="old"), 9, "approval_invalid"),
            (approval(req, new), 20, "approval_invalid"),
            (approval(req, old), 9, "approval_scope_denied"),
        ):
            with self.subTest(grant=grant, now=now):
                result = SyntheticRoute(req, (new,)).evaluate(grant, now, channel_id="route")
                self.assertEqual(result.decision.reason, expected)
                self.assertIsNone(result.receipt)

    def test_input_and_budget_gates_and_deterministic_ties(self):
        req = request("two\nlines", budget_units=5)
        short = endpoint("short", 0, max_input_chars=8)
        single = endpoint("single-line", 1, capabilities=("text_echo",))
        costly = endpoint("costly", 5)
        a = endpoint("a", 4)
        b = endpoint("b", 4)
        candidates = (costly, short, single, b, a)
        grant = approval(req, *candidates, limit=4)
        result = SyntheticRoute(req, candidates).evaluate(grant, 10)
        self.assertEqual(result.decision.selected_channel, "a")
        self.assertEqual(result.receipt.result.text, req.fixture.text)
        dispositions = {row.capability.channel_id: row.disposition for row in result.decision.candidates}
        self.assertEqual(dispositions["costly"], "budget_exceeded")
        self.assertEqual(dispositions["single-line"], "capability_mismatch")
        self.assertEqual(dispositions["short"], "capability_mismatch")
        self.assertEqual(result, SyntheticRoute(req, candidates[::-1]).evaluate(grant, 10))

    def test_manual_preference_is_exact_and_no_eligible_route_blocks(self):
        req = request()
        cheap = endpoint("cheap", 0)
        high = endpoint("high", 3)
        grant = approval(req, cheap, high)
        route = SyntheticRoute(req, (cheap, high))
        self.assertEqual(route.evaluate(grant, 9, channel_id="high").receipt.capability, high.capability)
        missing = SyntheticRoute(req, (cheap,)).evaluate(grant, 9, channel_id="missing")
        self.assertEqual(missing.decision.reason, "unknown_channel")
        self.assertIsNone(missing.receipt)
        empty = SyntheticRoute(req, ()).evaluate(grant, 9)
        self.assertEqual(empty.decision.reason, "no_eligible_channel")
        self.assertIsNone(empty.receipt)

    def test_automatic_selection_requires_multiline_capability_for_line_boundaries(self):
        single = endpoint("single", 1, capabilities=("text_echo",))
        multi = endpoint("multi", 3)
        for boundary in LINE_BOUNDARIES:
            with self.subTest(boundary=boundary):
                text = "north" + boundary + "south"
                req = request(text)
                result = SyntheticRoute(req, (single, multi)).evaluate(approval(req, single, multi), 9)
                self.assertEqual(result.decision.selected_channel, "multi")
                dispositions = {row.capability.channel_id: row.disposition for row in result.decision.candidates}
                self.assertEqual(dispositions["single"], "capability_mismatch")
                self.assertEqual(result.receipt.result.text, text)
                self.assertEqual(result.receipt.full_fixture_success_cost_units, 3)

        req = request("north south")
        result = SyntheticRoute(req, (single, multi)).evaluate(approval(req, single, multi), 9)
        self.assertEqual(result.decision.selected_channel, "single")
        self.assertEqual(result.receipt.full_fixture_success_cost_units, 1)

    def test_line_boundary_denies_incapable_explicit_and_automatic_routes_without_invocation(self):
        single = endpoint("single", 1, capabilities=("text_echo",))
        multi = endpoint("multi", 3)
        for text in ("north\u2028south", "\u2028north", "north\u2028", "\u2028"):
            with self.subTest(text=text):
                req = request(text)
                grant = approval(req, single, multi)
                with patch.object(SyntheticEndpoint, "_evaluate",
                                  side_effect=AssertionError("ineligible endpoint invoked")) as invoke:
                    named = SyntheticRoute(req, (single, multi)).evaluate(grant, 9, channel_id="single")
                    automatic = SyntheticRoute(req, (single,)).evaluate(grant, 9)
                    invoke.assert_not_called()
                self.assertEqual(named.decision.reason, "capability_mismatch")
                self.assertEqual(automatic.decision.reason, "no_eligible_channel")
                self.assertEqual(automatic.decision.candidates[0].disposition, "capability_mismatch")
                self.assertIsNone(named.receipt)
                self.assertIsNone(automatic.receipt)

        text = "north\u2028south"
        req = request(text)
        named = SyntheticRoute(req, (single, multi)).evaluate(approval(req, multi), 9, channel_id="multi")
        self.assertEqual(named.receipt.result.text, text)
        self.assertEqual(named.receipt.full_fixture_success_cost_units, 3)

    def test_fallback_filters_line_boundaries_before_invoking_alternate(self):
        first = endpoint("first", 2, outcome="unavailable_before_effect")
        single = endpoint("single", 1, capabilities=("text_echo",))
        multi = endpoint("multi", 3)
        for boundary in ("\n", "\u2028", "\u2029", "\x85"):
            with self.subTest(boundary=boundary):
                req = request("north" + boundary + "south", budget_units=5)
                initial_grant = approval(req, first)
                alternate_grant = approval(req, single, multi, ref="fixture:alternate", limit=5)
                denied = SyntheticRoute(req, (first, single, multi))
                denied.evaluate(initial_grant, 9, channel_id="first")
                with patch.object(SyntheticEndpoint, "_evaluate",
                                  side_effect=AssertionError("ineligible endpoint invoked")) as invoke:
                    result = denied.fallback(alternate_grant, 10, channel_id="single")
                    invoke.assert_not_called()
                self.assertEqual(result.fallback.disposition, "capability_mismatch")
                self.assertIsNone(result.receipt)
                self.assertIsNone(result.fallback.added_cost_units)

                eligible = SyntheticRoute(req, (first, single, multi))
                eligible.evaluate(initial_grant, 9, channel_id="first")
                result = eligible.fallback(alternate_grant, 10, channel_id="multi")
                self.assertEqual(result.decision.selected_channel, "multi")
                self.assertEqual(result.receipt.result.text, req.fixture.text)
                self.assertEqual(result.fallback.prior_cost_units, 2)
                self.assertEqual(result.fallback.added_cost_units, 3)
                self.assertEqual(result.fallback.full_fixture_success_cost_units, 5)

    def test_explicit_fallback_rechecks_and_records_full_cost(self):
        req = request(budget_units=9)
        first = endpoint("first", 3, outcome="unavailable_before_effect")
        alternate = endpoint("alternate", 5)
        route = SyntheticRoute(req, (first, alternate))
        initial_grant = approval(req, first, alternate)
        initial = route.evaluate(initial_grant, 9)
        self.assertEqual(initial.receipt.outcome, "no_effect")
        self.assertEqual(initial.receipt.attempt_cost_units, 3)
        self.assertIsNone(initial.receipt.full_fixture_success_cost_units)
        with self.assertRaises(ValueError):
            route.evaluate(initial_grant, 10)
        new_grant = approval(req, alternate, ref="fixture:fallback")
        result = route.fallback(new_grant, 10, channel_id="alternate")
        self.assertEqual(result.fallback.prior_decision_ref, initial.decision.reference())
        self.assertEqual(result.fallback.prior_receipt_ref, initial.receipt.receipt_ref)
        self.assertEqual(result.fallback.next_decision_ref, result.decision.reference())
        self.assertEqual(result.fallback.next_receipt_ref, result.receipt.receipt_ref)
        self.assertEqual(result.fallback.prior_approval_ref, initial_grant.approval_ref)
        self.assertEqual(result.fallback.next_approval_ref, new_grant.approval_ref)
        self.assertEqual(result.fallback.prior_cost_units, 3)
        self.assertEqual(result.fallback.added_cost_units, 5)
        self.assertEqual(result.fallback.full_fixture_success_cost_units, 8)
        self.assertEqual(result.receipt.full_fixture_success_cost_units, 8)
        self.assertEqual(result.decision.remaining_units, 6)
        direct = SyntheticRoute(req, (first, alternate)).evaluate(
            new_grant, 10, channel_id="alternate"
        )
        self.assertEqual(direct.receipt.outcome, result.receipt.outcome)
        self.assertEqual(direct.receipt.full_fixture_success_cost_units, 5)
        with self.assertRaises(ValueError):
            route.fallback(new_grant, 11, channel_id="alternate")

    def test_fallback_to_fresh_named_route_after_known_preselection_unavailability(self):
        req = request()
        first = endpoint("first", available=False)
        alternate = endpoint("alternate", 5)
        route = SyntheticRoute(req, (first, alternate))
        initial = route.evaluate(approval(req, first, alternate), 9, channel_id="first")
        self.assertIsNone(initial.receipt)
        self.assertEqual(initial.decision.reason, "channel_unavailable")
        result = route.fallback(approval(req, alternate, ref="fixture:fallback"), 10,
                                channel_id="alternate")
        self.assertEqual(result.fallback.trigger, "channel_unavailable")
        self.assertIsNone(result.fallback.prior_receipt_ref)
        self.assertEqual(result.fallback.full_fixture_success_cost_units, 5)

    def test_fallback_rejects_missing_fresh_approval_repeat_route_and_budget_exhaustion(self):
        req = request(budget_units=8)
        first = endpoint("first", 4, outcome="unavailable_before_effect")
        alternate = endpoint("alternate", 5)
        initial = approval(req, first)
        fresh = approval(req, first, alternate, ref="fixture:fallback")
        for grant, now, target, expected in (
            (replace(initial, adapter_bindings=fresh.adapter_bindings), 10,
             "alternate", "fresh_scoped_alternate_required"),
            (fresh, 8, "alternate", "fresh_scoped_alternate_required"),
            (fresh, 10, "first", "fresh_scoped_alternate_required"),
            (fresh, 10, "alternate", "budget_exceeded"),
            (fresh, 21, "alternate", "approval_invalid"),
            (approval(req, first, ref="fixture:fallback"), 10, "alternate", "approval_scope_denied"),
        ):
            with self.subTest(now=now, target=target, expected=expected):
                route = SyntheticRoute(req, (first, alternate))
                route.evaluate(initial, 9)
                result = route.fallback(grant, now, channel_id=target)
                self.assertEqual(result.fallback.disposition, expected)
                self.assertIsNone(result.receipt)

    def test_ambiguous_effect_and_cost_stay_unknown_without_another_invocation(self):
        req = request()
        first = endpoint("first", outcome="ambiguous_effect")
        alternate = endpoint("alternate")
        route = SyntheticRoute(req, (first, alternate))
        initial = route.evaluate(approval(req, first, alternate), 9, channel_id="first")
        self.assertEqual(initial.receipt.outcome, "unknown")
        self.assertEqual(initial.receipt.error.retry_class, "reconcile_first")
        self.assertEqual(initial.receipt.error.evidence_ref, initial.receipt.receipt_ref)
        self.assertIsNone(initial.receipt.attempt_cost_units)
        with patch.object(SyntheticEndpoint, "_evaluate", side_effect=AssertionError("retry")):
            blocked = route.fallback(approval(req, alternate, ref="fixture:fallback"), 10,
                                     channel_id="alternate")
        self.assertEqual(blocked.fallback.disposition, "effect_unknown")
        self.assertIsNone(blocked.fallback.prior_cost_units)
        self.assertIsNone(blocked.receipt)

    def test_fallback_rechecks_alternate_qualification_and_capability(self):
        req = request("two\nlines")
        first = endpoint("first", available=False)
        for alternate, expected in (
            (endpoint("alternate", status="unknown"), "qualification_unknown"),
            (endpoint("alternate", capabilities=("text_echo",)), "capability_mismatch"),
        ):
            with self.subTest(expected=expected):
                route = SyntheticRoute(req, (first, alternate))
                route.evaluate(approval(req, first), 9, channel_id="first")
                with patch.object(SyntheticEndpoint, "_evaluate", side_effect=AssertionError("retry")):
                    result = route.fallback(approval(req, alternate, ref="fixture:fallback"), 10,
                                            channel_id="alternate")
                self.assertEqual(result.fallback.disposition, expected)
                self.assertIsNone(result.receipt)

    def test_retry_mapping_conservative_for_unrecognized_and_unproven_errors(self):
        for code in ("anything", "fixture_unavailable_before_effect", "fixture_rejected_before_effect"):
            self.assertEqual(map_retry(code).certainty, "unknown")
        self.assertEqual(map_retry("timeout", "fixture:observation").certainty, "unknown")
        self.assertEqual(map_retry("fixture_unavailable_before_effect", "provider:external").certainty,
                         "unknown")
        self.assertEqual(map_retry("fixture_unavailable_before_effect", "fixture:observation").retry_class,
                         "explicit_control_review")
        self.assertEqual(map_retry("fixture_rejected_before_effect", "fixture:observation").retry_class,
                         "never")

    def test_rejected_attempt_and_success_are_ineligible_for_fallback(self):
        req = request()
        alternate = endpoint("alternate")
        for outcome in ("echo", "rejected_before_effect"):
            with self.subTest(outcome=outcome):
                first = endpoint("first", outcome=outcome)
                route = SyntheticRoute(req, (first, alternate))
                route.evaluate(approval(req, first), 9)
                with patch.object(SyntheticEndpoint, "_evaluate", side_effect=AssertionError("retry")):
                    blocked = route.fallback(approval(req, alternate, ref="fixture:fallback"), 10,
                                             channel_id="alternate")
                self.assertEqual(blocked.fallback.disposition, "prior_outcome_ineligible")
                self.assertIsNone(blocked.fallback.next_receipt_ref)

    def test_injected_adapters_duplicate_ids_and_invalid_envelopes_are_rejected(self):
        req = request()
        fixture = endpoint("fixture")
        with self.assertRaisesRegex(ValueError, "only builtin"):
            SyntheticRoute(req, (object(),))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            SyntheticRoute(req, (fixture, fixture))
        with self.assertRaises(ValueError):
            request(fixture=SyntheticRequest("other-version", "sample", "text"))
        with self.assertRaises(ValueError):
            request(budget_units=True)
