"""Pure fixture comparisons. No protected material, role creation, stores or calls."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "model-tools/q04-nc05-release-selector-r1")]
import test_nc05_release as rel
import test_source_compare_q04_r4b as src
import preregistration_join as join
import preparation as p


def bound(scope, key, ref):
    return dict(reference=ref, binding=p.identity(dict(
        context=p.identity(scope), obligation=key, reference=ref)))


def sample(terminal=True, *, alternate_release=False, alternate_attempt=False):
    packet, common, bodies = src.fixture(terminal)
    env = rel.envelope(rel.body())
    scope = packet["scope"]
    candidate = env["review"]["candidate_sha256"]
    envelope = p.identity(env)
    scope["release_ref"] = envelope if alternate_release else candidate
    common["scope_binding_ref"] = p.identity(scope)
    for body in bodies.values():
        body.update(common)
    if alternate_attempt:
        packet["history"]["attempt_ref"] = src.digest("another")
        bodies["authority_terminal"]["attempt_ref"] = src.digest("another")
    values = (env["candidate"]["policy_digest"], env["candidate"]["loader_closure_digest"],
              env["review"]["review_digest"])
    packet["reviews"] = {k:bound(scope, k, v) for k,v in zip(p.REVIEWS, values)}
    refs = {k:src.digest(k) for k in (*p.STAGE, *p.PORTS)}
    for group in ("enrollment", "providers"):
        for k in packet[group]:
            packet[group][k] = bound(scope, k, refs[k])
    refs.update({k:p.identity(body) for k,body in bodies.items()})
    h = packet["history"]
    pins = join.Expected(candidate, envelope, h["state"], h["attempt_ref"], refs)
    return packet, common, bodies, env, pins


class Join(unittest.TestCase):
    def check(self, reason, base, common, bodies, env, expected):
        raw, projections = src.pack(base, bodies)
        self.assertEqual(join.compare(raw, common, projections, rel.encode(env), expected),
                         p.deny(reason, history="UNKNOWN", authority=False, dispatch=False,
                                registered=False, accepted=False))

    def test_both_reference_routes_still_hold(self):
        for mode in (True, False):
            self.check("HOLD_SYNTHETIC_PREREGISTRATION_MATCH_ONLY", *sample(mode))

    def test_unknown_stops_before_release(self):
        base, x, bodies, env, pins = sample()
        with patch.object(join.release, "select") as select:
            self.check("HOLD_ORIGINAL_READBACK_ONLY", base, x, bodies, env,
                       replace(pins, history_state="UNKNOWN"))
            base["history"].update(state="UNKNOWN", attempt_ref=None, readbacks=None)
            raw = src.canon(base)
            self.assertEqual(join.compare(raw, None, None, None, pins)["reason"],
                             "HOLD_ORIGINAL_READBACK_ONLY")
            select.assert_not_called()

    def test_consistent_replacement_is_not_the_prior_attempt(self):
        old = sample()[-1]
        for other in (sample(False), sample(alternate_attempt=True)):
            raw, projections = src.pack(other[0], other[2])
            self.assertEqual(src.c.compare(raw, other[1], projections)["reason"], src.MATCH)
            self.check("HOLD_PRIOR_ATTEMPT", *other[:-1], old)

    def test_changed_original_with_recomputed_bindings(self):
        base, x, bodies, env, pins = sample()
        bodies["authority_terminal"]["observer_readback_ref"] = src.digest("another seal")
        raw, projections = src.pack(base, bodies)
        self.assertEqual(src.c.compare(raw, x, projections)["reason"], src.MATCH)
        self.check("HOLD_PRIOR_READBACK", base, x, bodies, env, pins)
        x["challenge_ref"] = src.digest("different cut")
        self.check("HOLD_PROJECTION_SHAPE_OR_CUT", base, x, bodies, env, pins)

    def test_envelope_is_not_candidate_or_interchangeable_review(self):
        self.check("HOLD_RELEASE_SCOPE", *sample(alternate_release=True))
        base, x, bodies, env, pins = sample()
        env["review"]["review_digest"] = src.digest("different review")
        self.assertEqual(join.release.select(rel.encode(env))["candidate_sha256"], pins.candidate_sha256)
        self.check("HOLD_RELEASE_SCOPE", base, x, bodies, env, pins)
        self.check("HOLD_RELEASE_REVIEW", base, x, bodies, env,
                   replace(pins, envelope_sha256=p.identity(env)))

    def test_locally_consistent_review_role_or_provider_is_not_detached_source(self):
        for bucket, keys, reason in (("reviews", p.REVIEWS, "HOLD_RELEASE_REVIEW"),
                                     ("enrollment", p.STAGE, "HOLD_ENROLLMENT_REFERENCE"),
                                     ("providers", p.PORTS, "HOLD_PROVIDER_REFERENCE")):
            for key in keys:
                with self.subTest(key=key):
                    base, x, bodies, env, pins = sample()
                    base[bucket][key] = bound(base["scope"], key, src.digest("replacement"))
                    raw, _ = src.pack(base, bodies)
                    self.assertEqual(p.inspect(raw)["reason"], "HOLD_SYNTHETIC_STRUCTURE_ONLY")
                    self.check(reason, base, x, bodies, env, pins)

    def test_invalid_or_missing_never_completes_a_stage(self):
        base, x, bodies, env, pins = sample()
        self.check("HOLD_EXPECTATIONS", base, x, bodies, env, replace(pins, references={}))
        base["providers"][p.PORTS[0]] = None
        self.check("HOLD_MISSING_REFERENCES", base, x, bodies, env, pins)
        base["origin"] = "native"
        self.check("HOLD_REAL_INPUT_ROUTE_NOT_SUPPORTED", base, x, bodies, env, pins)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or not result.testsRun or result.skipped or result.expectedFailures:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, scope="synthetic_only",
                          history="UNKNOWN", decision="HOLD", registered=False, accepted=False)))
