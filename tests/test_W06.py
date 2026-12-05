"""Bounded W06 fixtures. Expected values are constructed from the literal source."""
import base64
from dataclasses import replace
import hashlib
import json
import unittest
from unittest.mock import patch

from distillflow.channels import AdapterCapability, Qualification, RouteApproval, SyntheticEndpoint, SyntheticRoute
from distillflow.intent import Source, Span, analyze_intent, render_intent
from distillflow.output import FrozenResult, explanation_request, render_output


class IntentTests(unittest.TestCase):
    def setUp(self):
        self.value = "禁止 retry 2.50 ms at C:\\Acme\\一.py; x<=4; \u0065\u0301"
        self.raw = ("Goal: Inspect Acme\r\nRequirement: " + self.value + "\r\nRequirement: "
                    + self.value + "\r\nInference: maybe cached\nSuggestion: compare later\n").encode()
        value = self.value.encode()
        first = self.raw.index(value)
        self.source = Source.capture("fixture-A", self.raw, (Span("literal", first, first + len(value)),))

    def test_clear_bytes_bypass(self):
        for raw in (b"run once\r\n", b"\xef\xbb\xbfKeep -0.10%\x00", "保留\u2028单位".encode(),
                    b"\xff\x80\n", b'{"schema_version":"999"}', b"repeat\nrepeat\n",
                    b"Goal: example\n```py\nRequirement: x\nRequirement: x\n```"):
            with self.subTest(raw=raw):
                source = Source.capture("a", raw)
                result = render_intent(source, limit=len(raw))
                self.assertEqual((result.mode, result.payload), ("direct", raw))
                self.assertEqual(result.source_sha256, hashlib.sha256(raw).hexdigest())

    def test_cleaning_keeps_occurrences_roles_and_exact_source_bytes(self):
        direct = render_intent(self.source, limit=len(self.raw))
        self.assertEqual((direct.mode, direct.payload), ("direct", self.raw))
        result = render_intent(self.source, representation="json")
        self.assertEqual(result, render_intent(self.source, representation="json"))
        ir = json.loads(result.payload)
        self.assertEqual(["goal", "confirmed", "inferred", "suggested"], [r["role"] for r in ir["records"]])
        req = ir["records"][1]
        self.assertEqual(self.value, req["text"])
        self.assertEqual([self.raw.index(self.value.encode()), self.raw.rindex(self.value.encode())],
                         [a for a, b in req["ranges"]])
        kinds = [a["kind"] for a in ir["protected_spans"]]
        for kind in ("number", "path", "formula", "confirmed"):
            self.assertEqual(kinds.count(kind), 2)
        for atom in ir["protected_spans"]:
            original = self.raw[atom["start"]:atom["end"]]
            self.assertEqual(original, base64.b64decode(atom["bytes_b64"], validate=True))
            self.assertEqual(hashlib.sha256(original).hexdigest(), atom["sha256"])
        self.assertEqual(self.source.raw, self.raw)

    def test_direct_ir_and_overlapping_byte_ranges(self):
        raw = "x 1.2 N ≤ π".encode()
        src = Source.capture("a", raw, (Span("formula", 2, len(raw)), Span("unit", 6, 7)))
        atoms = analyze_intent(src)["protected_spans"]
        self.assertEqual([a["kind"] for a in atoms], ["formula", "unit", "number", "verbatim"])
        self.assertEqual(json.loads(render_intent(src, representation="json").payload)["records"][0]["text"], raw.decode())

    def test_clarification_and_literal_near_misses(self):
        for field in ("Ambiguity: target A or B?", "Conflict: size 2 or 5",
                      "Requirement: Do save\nRequirement: Do not save"):
            src = Source.capture("a", ("Goal: update\n" + field).encode())
            answer = render_intent(src, allow_raw_fallback=True)
            self.assertEqual((answer.mode, answer.payload), ("clarify", b""))
            self.assertTrue(answer.clarification_ranges)
        for raw in (b"print('Ambiguity: not a field')", b"Goal: run\nRequirement: Do not save backups",
                    b"Goal: run\nSuggestion: Do save\nRequirement: Do not save"):
            self.assertEqual(render_intent(Source.capture("a", raw)).mode, "direct")
        self.assertEqual(render_intent(Source.capture("a", b" \n")).mode, "clarify")

    def test_invalid_spans_and_digest(self):
        for span in (Span("x", -1, 2), Span("x", True, 2), Span("x", 1, 1), Span("x", 1, 4)):
            with self.assertRaises(ValueError):
                Source.capture("a", b"abc", (span,))
        with self.assertRaises(ValueError):
            replace(self.source, raw=b"other")

    def test_protected_prefix_uses_half_open_byte_offsets(self):
        raw = "Goal: 雪\r\nConflict: example".encode()
        prefix = raw.index(b"Conflict")
        value = raw.index(b"example")
        for start in range(prefix - 1, value + 1):
            with self.subTest(start=start):
                src = Source.capture("a", raw, (Span("literal", start, start + 1),))
                result = render_intent(src)
                if prefix <= start < value:
                    self.assertEqual((result.mode, result.payload, result.clarification_ranges),
                                     ("direct", raw, ()))
                    self.assertEqual(analyze_intent(src)["records"], [
                        {"role": "verbatim", "text": raw.decode(), "ranges": [[0, len(raw)]]}
                    ])
                else:
                    self.assertEqual((result.mode, result.clarification_ranges),
                                     ("clarify", ((value, len(raw)),)))

    def test_equivalent_json_and_count_basis(self):
        data = analyze_intent(self.source)
        proposal = json.dumps(data, ensure_ascii=True, indent=1).encode()
        result = render_intent(self.source, representation="json", proposed_json=proposal)
        self.assertEqual(("json", proposal, len(proposal), "bytes/v1"),
                         (result.mode, result.payload, result.byte_count, result.count_basis))

    def test_validation_and_fallback_bind_all_fields(self):
        good = render_intent(self.source, representation="json").payload
        for old, new in ((b'"schema_version":"1"', b'"schema_version":"2"'),
                         (b'"schema_version":', b'"schema_version":"2","schema_version":'),
                         (b"2.50 ms", b"2.50 s"), (b'"start":6', b'"start":false'),
                         (b'"task_id":', b'"unknown":1,"task_id":'),
                         (b'"confirmed"', b'"inferred"'), (b'"ranges"', b'"offsets"'),
                         (b'"source_sha256":"', b'"source_sha256":"0')):
            self.assertIn(old, good)
            proposal = good.replace(old, new, 1)
            for allow in (False, True):
                with self.subTest(old=old, allow=allow):
                    result = render_intent(self.source, representation="json", proposed_json=proposal,
                                           allow_raw_fallback=allow)
                    self.assertEqual(("raw_fallback", self.raw) if allow else ("blocked", b""),
                                     (result.mode, result.payload))

    def test_bad_encoding_size_and_dsl(self):
        src = Source.capture("b", b"\xffx")
        for limit, mode in ((1, "blocked"), (2, "raw_fallback")):
            r = render_intent(src, representation="json", allow_raw_fallback=True, limit=limit)
            self.assertEqual(r.mode, mode)
            self.assertLessEqual(r.byte_count, limit)
        for proposal in (b"{", b"\xff", b"null", b"[]"):
            r = render_intent(self.source, proposed_json=proposal, representation="json")
            self.assertEqual(r.mode, "blocked")
        for allow in (False, True):
            result = render_intent(self.source, representation="dsl", allow_raw_fallback=allow)
            self.assertEqual((result.mode, result.reason, result.payload), ("blocked", "dsl_not_enabled", b""))
        self.assertEqual(render_intent(self.source, representation="raw", limit=0).mode, "blocked")


class OutputTests(unittest.TestCase):
    def setUp(self):
        self.source = FrozenResult("P", "T", "r1", "partial", ("Measured -2.50 ms",),
                                   ("Do not retry",), "read only", ("stream interrupted",),
                                   ("fixture:diff:12",), "pending", "inspect diff")
        self.limit = 1024
        req = explanation_request(self.source, "en", self.limit, 7, 4)
        cap = AdapterCapability("local", "echo", "1", "v1", "price1", 3, 4096, ("text_echo",))
        self.endpoint = SyntheticEndpoint(cap, Qualification(cap.binding(), "supported_and_authorized",
                                                            "fixture:q", 1, 5))
        self.approval = RouteApproval("fixture:allow", req.binding(), (cap.binding(),), 3,
                                      1, 4, SyntheticRoute.POLICY_REVISION)

    def show(self, source=None, **overrides):
        policy = dict(max_bytes=self.limit, language="en", approval=self.approval,
                      endpoints=(self.endpoint,), now=2, budget_units=7, prior_units=4)
        return render_output(source or self.source, **(policy | overrides))

    def test_default_and_missing_authority_never_evaluate(self):
        with patch.object(SyntheticRoute, "evaluate", side_effect=AssertionError("unexpected dispatch")):
            for opts, reason in (({"language": None}, "default"), ({"approval": None}, "explanation_permission_required"),
                                 ({"language": "fr"}, "unsupported_language"), ({"max_bytes": 0}, "explanation_byte_limit")):
                view = self.show(**opts)
                self.assertEqual((view.reason, view.explanation_units, view.total_units), (reason, 0, 4))
                self.assertIsNone(view.route)

    def test_all_byte_limits_and_resolvable_failure(self):
        full = self.source.compact()
        for limit in range(len(full) + 1):
            view = self.show(max_bytes=limit, language=None)
            self.assertLessEqual(len(view.visible), limit)
            self.assertEqual(view.resolve(self.source.reference), full)
            if view.representation == "reference":
                self.assertEqual(view.resolve(json.loads(view.visible)["ref"]), full)
            if limit < len(full):
                self.assertIn(view.status, ("partial", "blocked"))
        self.assertEqual(json.loads(self.show(language=None).visible)["errors"], ["stream interrupted"])
        with self.assertRaises(KeyError):
            view.resolve("fixture:wrong")

    def test_explanation_keeps_values_and_separate_usage(self):
        for lang, field in (("en", "Next action"), ("zh", "下一步")):
            request = explanation_request(self.source, lang, self.limit, 7, 4)
            view = self.show(language=lang, approval=replace(self.approval, request_binding=request.binding()))
            self.assertEqual((view.representation, view.status, view.explanation_status),
                             ("explanation", "partial", "fixture_complete"))
            self.assertEqual((view.explanation_units, view.total_units), (3, 7))
            self.assertEqual(view.route.receipt.request_binding, request.binding())
            lines = [line.split(": ", 1) for line in view.visible.decode().split("\n")]
            self.assertEqual(lines[-1][0], field)
            self.assertEqual([json.loads(value) for label, value in lines],
                             ["P", "T", "r1", "partial", ["Measured -2.50 ms"], ["Do not retry"],
                              "read only", ["stream interrupted"], ["fixture:diff:12"], "pending", "inspect diff"])

    def test_changed_scope_permission_qualification_and_budget_deny_before_invocation(self):
        with patch.object(SyntheticEndpoint, "_evaluate", side_effect=AssertionError("unexpected invocation")):
            for opts in ({"language": "zh"}, {"now": 4}, {"prior_units": 3},
                         {"source": replace(self.source, project="other")},
                         {"source": replace(self.source, revision="r2")},
                         {"source": replace(self.source, permission="revoked")},
                         {"source": replace(self.source, errors=("other error",))},
                         {"endpoints": (replace(self.endpoint, qualification=None),)},
                         {"approval": replace(self.approval, limit_units=2)}):
                view = self.show(**opts)
                self.assertEqual(view.explanation_status, "blocked")
                self.assertIsNone(view.route.receipt)
                self.assertEqual((view.visible, view.explanation_units), ((opts.get("source") or self.source).compact(), 0))

    def test_interrupted_conversion_preserves_failure_and_unknown_charge(self):
        for outcome, charge in (("ambiguous_effect", None), ("rejected_before_effect", 3)):
            view = self.show(endpoints=(replace(self.endpoint, fixture_outcome=outcome),))
            self.assertEqual(view.visible, self.source.compact())
            self.assertEqual(view.explanation_status, "partial" if charge is None else "blocked")
            self.assertIsNotNone(view.route.receipt.error)
            self.assertEqual(view.explanation_units, charge)
            self.assertEqual(view.total_units, None if charge is None else 7)

    def test_route_scope_boundary_retains_result_and_usage(self):
        for field in ("project", "task", "revision"):
            boundary = replace(self.source, **{field: "s" * 256})
            request = explanation_request(boundary, "en", self.limit, 7, 4)
            approval = replace(self.approval, request_binding=request.binding())
            self.assertEqual(self.show(boundary, approval=approval).explanation_status, "fixture_complete")
            changed = replace(boundary, **{field: "s" * 257})
            with patch.object(SyntheticRoute, "evaluate", side_effect=AssertionError("unexpected route")):
                for limit, mode in ((self.limit, "compact"), (128, "reference"), (0, "empty")):
                    with self.subTest(field=field, limit=limit):
                        default = self.show(changed, language=None, max_bytes=limit)
                        denied = self.show(changed, approval=approval, max_bytes=limit)
                        self.assertIs(denied.source, changed)
                        self.assertEqual(denied.resolve(changed.reference), changed.compact())
                        self.assertEqual((denied.visible, denied.status, denied.representation),
                                         (default.visible, default.status, mode))
                        self.assertEqual((denied.explanation_status, denied.explanation_units,
                                          denied.total_units, denied.route), ("blocked", 0, 4, None))
                        if mode == "compact":
                            self.assertEqual(denied.reason, "route_request_ineligible")

    def test_complete_blocked_and_failed_status(self):
        for status in ("complete", "blocked", "failed"):
            src = replace(self.source, status=status, errors=() if status == "complete" else ("access denied",))
            self.assertEqual(json.loads(self.show(source=src, language=None).visible)["status"], status)
        with self.assertRaises(ValueError):
            replace(self.source, errors=())
