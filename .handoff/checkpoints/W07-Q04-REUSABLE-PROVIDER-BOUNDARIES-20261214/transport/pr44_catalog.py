"""PR44 metadata-only staging. No provider, installation, cleanup or authority.
Pass exact Git blob bytes (not checkout EOL conversions) via catalog().
Private evidence references only; never publish returned attempt indexes.
"""
from hashlib import sha256
import re

BASE = "a34433175d88e36a6beffa329786fb4d271d53d7"
PORT = "df_q04_ovl_claim_existing_transport_r1"
PINS = {
    ".handoff/model-tools/q04-personal-overlapped-observer-r1/q04_overlapped_eof_r1.h": "0cebd3f264058d2b5d681b72a059e059c957e7d9feef2e33c30b64898ab2bd6a",
    ".handoff/model-tools/q04-personal-overlapped-observer-r1/q04_overlapped_eof_r1.c": "44d9b8c89bd515ba4a2ffa479284b7c5751d771334829d3e51f7bd4a4eeaaf33",
    "personal/w07-q04-k-pr44-adapter-r1/q04_k_pr44_adapter_r1.c": "8e9dba89e4f91836f7ea5fcb1ca4e15bc7258b11e1ab43ed610dce49b980ee61",
    "personal/w07-q04-k-pr44-adapter-r1/q04_k_pr44_adapter_r1.h": "efd0c68d5fd8397801f9aa904bdb4a675b4141cc01a224c2983458a8a63ae7b4"
}
REQUIRED = (
    "fresh_attempt_transport_role_holder_binding", "distinct_single_use_transport_permit",
    "existing_local_overlapped_byte_pipe", "exclusive_reader_all_writers_closed",
    "private_manual_reset_event_only", "stable_retained_context_and_borrowed_handles",
    "bounded_submission_and_deadline", "raw_33_then_eof_capacity_34",
)
POLICY = {
    "source_and_inert_registration_schema": "retain_versioned_review_at_project_close",
    "registration_history_and_cleanup_receipts": "retain_private_append_only",
    "temporary_roles_and_grants": "expire_or_revoke_per_attempt_never_reuse",
    "credentials_live_handles_and_authorizations": "never_catalog",
    "pending_or_unknown_io": "retain_holder_context_and_handles_no_replay",
}
HOLD = dict(provider_bound=False, dispatch_allowed=False, cleanup_allowed=False,
            acceptance=False, status="HOLD")


def catalog(blobs):
    if type(blobs) is not dict or blobs.keys() != PINS.keys():
        raise ValueError("need exact PR44 source set")
    for path, expected in PINS.items():
        data = blobs[path]
        if type(data) is not bytes or sha256(data).hexdigest() != expected:
            raise ValueError("source mismatch")
    return dict(HOLD, version="PR44-catalog-r1", base=BASE, port=PORT,
                sha256=PINS.copy(), required_runtime_facts=list(REQUIRED),
                retention=POLICY.copy(), source_pin_match=True)


def evidence_index(scope, records):
    """Project private metadata into immutable ordered references. Hashes alone
    do not prove scope, order, original availability, disposition or cleanup."""
    def digest(s):
        return type(s) is str and re.fullmatch("[0-9a-f]{64}",s) and s != "0"*64

    if not digest(scope) or type(records) is not list:
        raise ValueError("invalid metadata")
    expected = ("spent_nonpending", "sealed_readback_or_rejection",
                "private_retirement", "borrowed_objects_returned", "role_retirement")
    refs = []
    for row in records:
        if type(row) is not dict or set(row) != {"scope","kind","receipt_sha256"}:
            raise ValueError("unexpected fields")
        h = row["receipt_sha256"]
        if row["scope"] != scope or not digest(h) or h in refs:
            raise ValueError("scope or receipt mismatch")
        if len(refs) >= len(expected) or row["kind"] != expected[len(refs)]:
            raise ValueError("incomplete or unordered disposition")
        refs.append(h)
    return dict(HOLD, scope=scope, private_only=True, verified=False,
                references=dict(zip(expected,refs)), missing=list(expected[len(refs):]))


if __name__ == "__main__":
    import json
    import sys
    from pathlib import Path
    if len(sys.argv) != 2:
        raise SystemExit("usage: python pr44_catalog.py EXACT_GIT_EXPORT")
    root = Path(sys.argv[1]).resolve(strict=True)
    def read(p):
        path = root / p
        if path.resolve(strict=True) != path or not path.is_file() or path.stat().st_size > 16384:
            raise ValueError("unsafe or unexpected source")
        return path.read_bytes()
    print(json.dumps(catalog({p:read(p) for p in PINS}), sort_keys=True))

