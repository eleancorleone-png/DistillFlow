"""Offline Q04 join guard. No privileges, real keys, registration or launch.
CLI: python -I -B q04_attempt_join.py <two-receipts.txt
stdin: first the JSON payload of DF_Q04_ORIGIN_RESULT from job 151192676020,
then DF_Q04_PIPE_RESULT from job 151193660082. Strip only the log prefixes.
The pinned pair *must* return HOLD. Exit 0 verifies that refusal, not acceptance.

Future projection only: a protected bridge, not this module, must authenticate
the distinct E, K, W records, pre-issued attempt and inline grant, held-object
identity, durable receipt sink and independent observer's lease. Never take
these facts from caller input. No successful comparison grants authority.
"""
import hashlib
import json
import re
import sys

PINS = ("b3ea68462c7012ccf6c2aaa4468af3e59b433f212655673116b69c70c38cb76e",
        "af02d789e0f9ce5e5c3a84a275797ac08c5e7452e57780d2f7e67d0203d68375")
EMITTER = "26f265a52a53930b4666b4503ae62d9145049f168c8f16968530c20dfecc59cb"
UNKNOWN = "HOLD_UNKNOWN"
COMMON = {"attempt", "run", "commit", "image", "source", "grant", "generation",
          "origin_scope", "process", "stream", "e_role", "k_role", "w_role"}
EXTRA = {"capture": {"actor", "count", "eof", "exit_code", "sha256", "consume"},
         "seal": {"actor", "count", "sha256", "file", "seal_id", "consume"},
         "readback": {"actor", "count", "sha256", "before", "after", "seal_id",
                      "lease", "confirmation", "eof"}}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def token(x, n=64):
    return type(x) is str and re.fullmatch("[0-9a-f]{%d}" % n, x) is not None and x != "0"*n


def frame(attempt):
    return digest(("E" + attempt).encode("ascii"))


def check_archived_pair(lines):
    if len(lines) != 2 or any(type(b) is not bytes for b in lines):
        return dict(status=UNKNOWN)
    if tuple(map(digest, lines)) != PINS:
        return dict(status="HOLD_INPUT_PIN")
    w, e = map(json.loads, lines)
    if not (w["run_id"] == "49149434867" and e["run_id"] == "49149742790"
            and w["observer_sha256"] == frame(w["attempt"])
            and e["frame_sha256"] == frame(e["attempt"])
            and e["source_sha256"] == EMITTER
            and e["read_count"] == w["bytes"] == 33 and e["exit_code"] == 0
            and e["eof_observed"] and e["eof_read_count"] == 0
            and w["reader_and_holder_same_file_id_info"] and w["exact_file_eof"]):
        return dict(status="HOLD_INPUT_CONTEXT")
    conflicts = [k for k in ("attempt", "run_id", "commit") if w[k] != e[k]]
    if w["observer_sha256"] != e["frame_sha256"]:
        conflicts.append("frame_sha256")
    return dict(status="HOLD_MIXED_ATTEMPTS" if conflicts else "HOLD_LIVE_ORIGIN_UNBOUND",
                conflicts=conflicts, receipt_sha256=PINS, run_ids=[w["run_id"], e["run_id"]],
                raw_frame_digests_recomputed=2, same_attempt_verified=False,
                ports_bound=0, launch_authorized=False, acceptance=False, retry=False)


def compare_future(pin, capture, seal, readback):
    """No live entry. Link only authenticated projections in a NEW attempt.

    'consume' must be a separately attested consumption record, 'file' a
    protected volume+FileId+stream binding, 'lease' the scoped W read grant
    independently rechecked as 'confirmation'. All IDs opaque digests except
    attempt and commit. Trust, time and ordering are external preconditions.
    """
    if type(pin) is not dict or set(pin) != COMMON:
        return UNKNOWN
    if any(not token(v, {"attempt":32, "commit":40}.get(k, 64)) for k,v in pin.items()):
        return UNKNOWN
    if pin["attempt"] in ("d64cbe6d78eb4f6497e8a8f13123bbfd","4ec8acc5ffa24bcc8915cfa38260b3c0"):
        return "HOLD_ARCHIVED_ATTEMPT"
    if pin["source"] != EMITTER or len({pin[k] for k in ("e_role","k_role","w_role")}) != 3:
        return "HOLD_REGISTRY"
    for (kind, fields), role, row in zip(EXTRA.items(), ("e_role","k_role","w_role"),
                                         (capture,seal,readback)):
        if type(row) is not dict or set(row) != COMMON | fields:
            return UNKNOWN
        if any(type(row[k]) is not str or row[k] != pin[k] for k in COMMON):
            return "HOLD_CROSS_ATTEMPT_OR_ORIGIN"
        if not token(row["actor"]) or row["actor"] != pin[role]:
            return "HOLD_ROLE"
        if type(row["count"]) is not int or row["count"] != 33 or not token(row["sha256"]) or row["sha256"] != frame(pin["attempt"]):
            return "HOLD_FRAME"
    if (capture["eof"] is not True or readback["eof"] is not True or
            type(capture["exit_code"]) is not int or capture["exit_code"] != 0):
        return "HOLD_TERMINAL"
    for left, right in ((capture["consume"], seal["consume"]),
                         (seal["seal_id"], readback["seal_id"]),
                         (seal["file"], readback["before"]),
                         (seal["file"], readback["after"]),
                         (readback["lease"], readback["confirmation"])):
        if not token(left) or not token(right) or left != right:
            return "HOLD_OBJECT_OR_RECEIPT"
    return "MATCH_PROJECTION_ONLY"


if __name__ == "__main__":
    raw = sys.stdin.buffer.read(8193)
    r = check_archived_pair(raw.splitlines() if len(raw) <= 8192 else [])
    print(json.dumps(r, sort_keys=True))
    sys.exit(0 if r["status"] == "HOLD_MIXED_ATTEMPTS" else 2)
