"""R4b offline synthetic historical-source comparison; no source access."""
from hashlib import sha256
import json
from preparation import SCOPE, SIZE, duplicate_free, exact, identity, inspect, pin

SHARED = ("scope_binding_ref", "lineage_ref", "cut_ref", "challenge_ref",
          "authority_head_ref", "revocation_head_ref")
CUT = ("intake_root_ref", "coverage_start_ref", "coverage_end_ref")
FIELDS = {
    "outer_intake": CUT + ("unresolved_count", "attempt_count"),
    "latest_head": ("checkpoint_ref",) + CUT + ("generation", "continuity_ref"),
    "revocation_head": ("issuer_ref", "revocation_proof_ref"),
    "authority_no_prior_scope": ("absence_proof_ref", "intake_root_ref", "effect_count"),
    "authority_terminal": ("attempt_ref", "historical_binding_ref", "intake_root_ref",
                           "os_terminal_ref", "authority_outcome_ref", "observer_readback_ref",
                           "custody_seal_ref", "held_object_ref", "object_generation_ref",
                           "observation_join_ref")
}


def compare(raw_packet, common, projections):
    """Compare existing synthetic canonical projections, not raw originals.

    `common` is a separately supplied expected cut. This routine cannot verify
    its provenance. Every return stays HOLD, including matching structures.
    """
    def status(reason):
        return {"decision": "HOLD", "reason": reason, "live_verified": 0,
                "permits_registration": False, "permits_provider_binding": False,
                "permits_link": False, "permits_execution": False, "retry": False}

    try:
        # Inherit all packet-level checks from the existing R4b classifier.
        stage = inspect(raw_packet)["reason"]
        if stage == "HOLD_ORIGINAL_READBACK_ONLY":
            return status(stage)
        if stage not in {"HOLD_SYNTHETIC_STRUCTURE_ONLY", "HOLD_MISSING_REFERENCES"}:
            return status("HOLD_PACKET_NOT_COMPARABLE")
        packet = json.loads(raw_packet.decode("ascii"), object_pairs_hook=duplicate_free)
        if not exact(common, SHARED) or not all(pin(v) for v in common.values()):
            return status("HOLD_EXPECTED_CUT")
        if not exact(packet["scope"], SCOPE) or common["scope_binding_ref"] != identity(packet["scope"]):
            return status("HOLD_EXPECTED_CUT")
        h = packet["history"]
        refs = h["readbacks"]
        if not exact(projections, refs) or any(name not in FIELDS for name in refs):
            return status("HOLD_PROJECTION_SET")
        bodies = {}
        for name, raw in projections.items():
            if type(raw) is not bytes or not 0 < len(raw) <= SIZE:
                return status("HOLD_PROJECTION_BYTES")
            b = json.loads(raw.decode("ascii"), object_pairs_hook=duplicate_free)
            if (not exact(b, ("obligation",) + SHARED + FIELDS[name]) or
                b["obligation"] != name or any(b[k] != common[k] for k in SHARED)):
                return status("HOLD_PROJECTION_SHAPE_OR_CUT")
            if any((not pin(v) if k.endswith("_ref") else type(v) is not int or v < 0)
                   for k, v in b.items() if k != "obligation"):
                return status("HOLD_PROJECTION_FIELDS")
            d = sha256(raw).hexdigest()
            if d != identity(b) or d != refs[name]["reference"]:
                return status("HOLD_PROJECTION_DIGEST")
            bodies[name] = b
        intake, head = bodies["outer_intake"], bodies["latest_head"]
        if intake["unresolved_count"] or any(intake[k] != head[k] for k in CUT):
            return status("HOLD_COVERAGE")
        if h["state"] == "NO_PRIOR_REFERENCE_ONLY":
            a = bodies["authority_no_prior_scope"]
            if intake["attempt_count"] != 0 or a["effect_count"] != 0 or a["intake_root_ref"] != intake["intake_root_ref"]:
                return status("HOLD_ABSENCE_BINDING")
        else:
            a = bodies["authority_terminal"]
            if (intake["attempt_count"] == 0 or a["attempt_ref"] != h["attempt_ref"] or
                a["intake_root_ref"] != intake["intake_root_ref"] or
                len({a[k] for k in FIELDS["authority_terminal"]}) != len(FIELDS["authority_terminal"])):
                return status("HOLD_TERMINAL_BINDING")
        return status("HOLD_SYNTHETIC_HISTORY_PROJECTIONS_MATCH_ONLY")
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError):
        return status("HOLD_INVALID_PROJECTION")
