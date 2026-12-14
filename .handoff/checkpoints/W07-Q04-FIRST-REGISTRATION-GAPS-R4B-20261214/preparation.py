"""Offline Q04 planning classifier. No paths/selectors, authority or effect."""
import hashlib
import json
import re
import sys

STAGE = (
    "provider_origin_and_operation", "executor_primary_user_and_restricting_sid",
    "issuer_identity_and_trust_anchor", "observer_principal_and_sink_owner",
    "stager_identity_and_provision_scope",
)
REVIEWS = ("token_job_handle_and_image_policy", "closed_binary_and_loader_manifest",
           "independent_review_native_provider")
PORTS = (
    "df_q04_k_claim_capture_once_context_r1", "df_q04_k_verify_capture_origin_context_r1",
    "df_q04_ovl_claim_existing_transport_r1", "df_q04_read33_acquire_verified_lease_r1",
    "df_q04_read33_confirm_verified_lease_r1", "df_q04_read33_consume_and_read_r2",
)
SCOPE = ("host_ref", "boot_ref", "release_ref", "scope_ref")
HEX = re.compile(r"[0-9a-f]{64}\Z")
SIZE = 16000

def pin(v):
    return type(v) is str and HEX.fullmatch(v) and v != "0" * 64

def exact(d, keys):
    return type(d) is dict and set(d) == set(keys)

def identity(m):
    return hashlib.sha256(json.dumps(m, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode("ascii")).hexdigest()

def deny(reason, **details):
    return dict(decision="HOLD", reason=reason, permits_registration=False,
                permits_provider_binding=False, permits_link=False, permits_execution=False,
                retry=False, live_verified=0, **details)

def duplicate_free(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("duplicate")
    return d

def sanitize_group(group, keys, binding):
    if not exact(group, keys):
        raise ValueError("keys")
    missing = []
    seen = []
    for name in keys:
        item = group[name]
        if item is None:
            missing.append(name)
            continue
        if not exact(item, ("reference", "binding")) or not pin(item["reference"]) or item["binding"] != identity(dict(context=binding, obligation=name, reference=item["reference"])):
            raise ValueError("cross binding")
        seen.append(item["reference"])
    return missing, seen

def inspect(raw):
    try:
        if not isinstance(raw, bytes) or not 0 < len(raw) <= SIZE:
            return deny("HOLD_INPUT")
        x = json.loads(raw.decode("ascii"), object_pairs_hook=duplicate_free)
        if not exact(x, ("schema","origin","scope","history","reviews","enrollment","providers")):
            return deny("HOLD_SHAPE")
        if x["schema"] != "Q04.OFFLINE.PREPARATION.R1" or x["origin"] != "synthetic_only":
            return deny("HOLD_REAL_INPUT_ROUTE_NOT_SUPPORTED")
        if not exact(x["scope"], SCOPE) or not all(pin(v) for v in x["scope"].values()):
            return deny("HOLD_SCOPE")
        bind = identity(x["scope"])
        history=x["history"]
        if not exact(history, ("state", "readbacks", "attempt_ref")):
            return deny("HOLD_HISTORY_SHAPE")
        if history["state"] == "UNKNOWN":
            return deny("HOLD_ORIGINAL_READBACK_ONLY")
        if history["state"] not in {"NO_PRIOR_REFERENCE_ONLY", "TERMINAL_REFERENCE_ONLY"}:
            return deny("HOLD_HISTORY_SHAPE")
        terminal = history["state"] == "TERMINAL_REFERENCE_ONLY"
        if (terminal and not pin(history["attempt_ref"])) or (not terminal and history["attempt_ref"] is not None):
            return deny("HOLD_HISTORY_ATTEMPT")
        history_binding=identity(dict(scope_binding=bind, attempt_ref=history["attempt_ref"], state=history["state"]))
        expect=("outer_intake","latest_head","revocation_head", "authority_terminal" if terminal else "authority_no_prior_scope")
        gaps, r1=sanitize_group(history["readbacks"],expect,history_binding)
        if gaps:
            return deny("HOLD_HISTORY_REFERENCES_MISSING", missing=gaps)
        requirements=[]
        refs=list(r1)
        for bucket,keys in (("reviews",REVIEWS),("enrollment",STAGE),("providers",PORTS)):
            absent,resources=sanitize_group(x[bucket],keys,bind)
            requirements.extend(absent)
            refs.extend(resources)
        if len(set(refs)) != len(refs):
            return deny("HOLD_EVIDENCE_ROLE_ALIAS")
        if requirements:
            return deny("HOLD_MISSING_REFERENCES",missing=requirements)
        return deny("HOLD_SYNTHETIC_STRUCTURE_ONLY",missing=[])
    except (ValueError,TypeError,KeyError,RecursionError,UnicodeError):
        return deny("HOLD_INVALID_PACKET")

if __name__ == "__main__":
    print(json.dumps(inspect(sys.stdin.buffer.read(SIZE+1)),sort_keys=True))
    raise SystemExit(79)
