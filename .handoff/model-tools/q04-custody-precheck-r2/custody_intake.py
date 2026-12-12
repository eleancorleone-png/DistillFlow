"""Q04/NC05/H1 synthetic comparison only. No reference is dereferenced.
stdin: exact frozen pending JSON; or separate synthetic envelope containing
a reference map for the one fixture below. All paths hold, exit 79.
"""
from hashlib import sha256
import json
import sys

PIN = "14ce72f870d5ed0465099e34a6ce12dd99b451e3c243d75d380806dd91bc2363"
LABEL = "q04_h1_synthetic_comparison_only_r2"
MAX_BYTES = 16384
FIELDS = {
    "issuer": ("principal", "enrollment", "trust_anchor", "grant",
               "revocation_head", "consume_receipt", "original_readback"),
    "custody": ("principal", "protected_parent", "seal_authority"),
    "observer": ("principal", "receipt", "lease", "held_object"),
}
REFS = tuple(r + "." + f + "_ref" for r, fs in FIELDS.items() for f in fs)
HOLD = dict(status="HOLD_UNKNOWN", dispatch=False, retry=False, activate=False,
            authorized=False, native_calls=0, acceptance=False, readback_run=False,
            recovery="original_authoritative_readback_only")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("ambiguous keys")
    return obj


def fixture():
    # Fixed synthetic identifiers, NOT an authenticated expectation source.
    frame = dict(schema=LABEL, pending_sha256=PIN, scope="Q04/NC05/H1",
                 attempt="synthetic:A01", generation="synthetic:G01",
                 original="synthetic:U1-held-01", parent="synthetic:seal-parent-01",
                 slot="Q04-NC05-RB-01.seal", prior_effect="unknown")
    prefix = json.dumps(frame, sort_keys=True, separators=(",", ":"))
    frame["refs"] = {f:"synthetic:" + sha256((prefix + "|" + f).encode()).hexdigest()
                     for f in REFS}
    return frame


def compare(data):
    def hold(reason, **fields):
        return {**HOLD, "reason":reason, **fields}

    if type(data) is not bytes or not 0 < len(data) <= MAX_BYTES:
        return hold("invalid_input")
    try:
        body = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return hold("invalid_json_or_duplicate")
    if sha256(data).hexdigest() == PIN:
        return hold("pinned_pending_unbound", missing=[
            ref for ref in REFS if body[ref.split(".")[0]][ref.split(".")[1]] is None])
    expected = fixture()
    if type(body) is not dict or body.keys() != expected.keys():
        return hold("unsupported_or_drifted")
    if any(body[k] != expected[k] for k in expected if k != "refs"):
        return hold("wrong_original_scope_or_attempt")
    refs = body["refs"]
    if type(refs) is not dict or refs.keys() != expected["refs"].keys():
        return hold("incomplete_or_extra_ref")
    if any(type(v) is not str for v in refs.values()) or len(set(refs.values())) != len(REFS):
        return hold("unbound_or_ambiguous_ref")
    if refs != expected["refs"]:
        return hold("ref_mismatch")
    return hold("synthetic_comparison_match_only")


if __name__ == "__main__":
    print(json.dumps(compare(sys.stdin.buffer.read(MAX_BYTES + 1)), sort_keys=True))
    sys.exit(79)
