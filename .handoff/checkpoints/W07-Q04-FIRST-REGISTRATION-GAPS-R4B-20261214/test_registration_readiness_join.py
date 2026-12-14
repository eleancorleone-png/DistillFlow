"""Only fixed in-memory synthetic ports. No AEM store, terminal or network."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
MT = HERE.parents[1] / "model-tools"
sys.path[:0] = [str(HERE), str(MT / "q04-nc05-release-selector-r1"),
                str(MT / "df-aem-001/r1"), str(MT / "q04-nc05-native-fixed-entry-r1")]
import test_preregistration_join as pre
import test_nc05_readiness as kw
import registration_readiness_join as joint
from registration_readiness_join import Binding, Cut, Reading, issuer


class Ports:
    def __init__(self, rows, cut):
        self.log = []
        self.rows = {name: (seen, raw) for name, (_, seen, raw) in zip(joint.STAGES, rows)}
        self.rows["before"] = Reading(cut, "REGISTERED_REFERENCE_ONLY", "UNREVOKED_REFERENCE_ONLY", 4)
        self.rows["confirm"] = replace(self.rows["before"], tick=5)

    def read(self, stage):
        self.log.append(stage)
        result = self.rows[stage]
        if isinstance(result, Exception):
            raise result
        return result

    def before(self): return self.read("before")
    def registrar_enroll(self): return self.read("registrar.enroll")
    def issuer_grant(self): return self.read("I.grant")
    def custody_ready(self): return self.read("K.ready")
    def observer_arm(self): return self.read("W.arm")
    def confirm(self): return self.read("confirm")


def fixture(terminal=True, *, reuse_prior=False, delta=None, w=None):
    base, common, bodies, env, exp = pre.sample(terminal)
    packet, projections = pre.src.pack(base, bodies)
    r = dict(zip(kw.FIELDS, kw.P))
    r.update(manifest=exp.candidate_sha256)
    if reuse_prior:
        r.update(attempt=exp.attempt_ref)
    r.update(delta or {})

    def original(stage, role):
        raw = ("unsigned-synthetic-" + stage).encode()
        b = Binding(kw.FIXED["operation"], r["attempt"], stage, role, "fixture-" + stage,
                    sha256(raw).hexdigest(), len(raw), "original", "private")
        return b, replace(b), raw

    reg = original("registrar.enroll", "registrar")
    grant = original("I.grant", "issuer")
    r.update(enrollment=reg[0].sha256)
    pair = kw.pair(k={"pins": r}, w={"pins": r, **(w or {})})
    rows = (reg, grant, *pair)
    pins = issuer.Pins(1, bytes.fromhex(issuer.PROFILE), bytes.fromhex(issuer.SCHEDULE),
                       *(bytes.fromhex(r[key]) for key in ("manifest","host_boot","attempt","enrollment")),
                       *(sha256(name).digest() for name in (b"observer preparation",b"fixture",b"identity")),
                       *(bytes.fromhex(r[key]) for key in ("issuer","executor","custodian","observer")),
                       bytes.fromhex(grant[0].sha256), 7, 1, 8)
    records = tuple(row[0] for row in rows)
    readiness = tuple(r[k] for k in kw.FIELDS)
    context = joint.fixture_context(packet, pins, readiness, records)
    cut = Cut(context, *(pre.src.digest(k) for k in ("fresh", "current", "revocation")))
    return dict(packet=packet, common=common, projections=projections,
                descriptor=pre.rel.encode(env), expected=exp, pins=pins, readiness=readiness,
                records=records, current=cut, ports=Ports(rows, cut))


ORDER = ("before", *joint.STAGES, "confirm")


class Registration(unittest.TestCase):
    def check(self, inputs, reason, calls):
        result = joint.compare(**inputs)
        self.assertEqual(result, pre.p.deny(reason, history="UNKNOWN", authority=False,
                                           dispatch=False, registered=False, accepted=False))
        self.assertEqual(inputs["ports"].log, list(ORDER[:calls]))

    def test_existing_history_routes_and_four_held_originals(self):
        with patch.object(issuer, "consume") as consume, patch.object(issuer, "revoke") as revoke:
            for old in (True, False):
                self.check(fixture(old), "HOLD_SYNTHETIC_READINESS_MATCH_ONLY", 6)
            consume.assert_not_called()
            revoke.assert_not_called()

    def test_unknown_or_reused_prior_attempt_never_touches_ports(self):
        data = fixture()
        data["expected"] = replace(data["expected"], history_state="UNKNOWN")
        self.check(data, "HOLD_ORIGINAL_READBACK_ONLY", 0)
        self.check(fixture(reuse_prior=True), "HOLD_ATTEMPT_SCOPE", 0)
        self.check(fixture(delta={"manifest": pre.src.digest("other")}), "HOLD_ATTEMPT_SCOPE", 0)

    def test_shared_fields_match_both_readiness_and_issuer(self):
        for key in ("issuer","executor","custodian","observer","host_epoch","attempt","release",
                    "registration","grant_hash"):
            with self.subTest(key=key):
                data = fixture()
                data["pins"] = replace(data["pins"], **{key: sha256(b"other").digest()})
                self.check(data, "HOLD_READINESS_PINS", 0)
        data = fixture()
        data["pins"] = replace(data["pins"], observer=data["pins"].executor)
        self.check(data, "HOLD_READINESS_PINS", 0)
        for i in range(len(joint.STAGES)):
            data = fixture()
            records = list(data["records"])
            records[i] = replace(records[i], role="executor")
            data["records"] = tuple(records)
            self.check(data, "HOLD_READINESS_PINS", 0)

    def test_issuer_generation_and_readiness_generation_are_not_substitutable(self):
        data = fixture()
        data["pins"] = replace(data["pins"], generation=8)
        self.check(data, "HOLD_CURRENT_CUT", 0)
        data = fixture()
        other = fixture(delta={"generation": pre.src.digest("new registration")})
        other["current"] = data["current"]
        self.check(other, "HOLD_CURRENT_CUT", 0)

    def test_replaced_original_bytes_or_source_stops_at_that_port(self):
        for n, (stage, reason) in enumerate(zip(joint.STAGES, (
                "HOLD_REGISTRATION_READBACK", "HOLD_GRANT_READBACK", "HOLD_READY_PAIR", "HOLD_READY_PAIR"))):
            for swap in (True, False):
                with self.subTest(stage=stage, swap=swap):
                    data = fixture()
                    rows = data["ports"].rows
                    pin, raw = rows[stage]
                    rows[stage] = (replace(pin, source="another"), raw) if swap else (pin, raw+b" ")
                    self.check(data, reason, 2+n)

    def test_separately_pinned_observer_must_still_follow_and_bind_custody(self):
        for w in ({"custody_sha256":pre.src.digest("other")}, {"tick":2}, {"tick":5}):
            self.check(fixture(w=w), "HOLD_READY_PAIR", 5)

    def test_held_unknown_or_revoked_never_become_current(self):
        for phase, reason, calls in (("before","HOLD_CURRENT_UNCONFIRMED",1),
                                     ("confirm","HOLD_CUT_CHANGED",6)):
            for delta in ({"registration":"HELD"}, {"authorization":"UNKNOWN"},
                          {"authorization":"REVOKED"}, {"tick":8}, {"tick":True}):
                data = fixture()
                rows = data["ports"].rows
                rows[phase] = replace(rows[phase], **delta)
                self.check(data, reason, calls)

    def test_current_cut_changes_and_clock_regression_do_not_replay(self):
        for key in ("context","challenge","authority_head","revocation_head","tick"):
            data = fixture()
            rows = data["ports"].rows
            delta = (dict(tick=3) if key == "tick" else
                     dict(cut=replace(data["current"], **{key:pre.src.digest("changed")})))
            rows["confirm"] = replace(rows["confirm"], **delta)
            self.check(data, "HOLD_CUT_CHANGED", 6)

    def test_every_failed_read_is_single_shot_without_leaking_details(self):
        for n, key in enumerate(ORDER):
            data = fixture()
            data["ports"].rows[key] = OSError("private test diagnostic")
            self.check(data, "HOLD_READ_PORT", n+1)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful() or not result.testsRun or result.skipped or result.expectedFailures:
        raise SystemExit(1)
    print(json.dumps(dict(passed=result.testsRun, scope="synthetic_only", history="UNKNOWN",
                          decision="HOLD", registered=False, accepted=False, retry=False)))
