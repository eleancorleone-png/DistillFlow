"""DF.W07.FILE.REVIEW.R29/1 - offline Personal review-only artifact.

Ship THIS FILE ONLY, outside any effect-capable installation. Invoke the
pinned, trusted interpreter: python -I -S -B file_review_r29.py review
Input: one bounded ASCII JSON metadata document on stdin, then EOF. No paths,
keys for signing, original data, configurations or live handles. Redirect
only previously authorized sanitized exports, never an original or live DB.
Output: one diagnostic on stdout. ALL exits deny effects. No fallback/retry.

This is an explicit new projection, NOT a built-in R27 export. The JSON is
{"project":p,"ticket":t,"before":old,"after":current}. p,t are nonzero
lowercase 32-byte hex; old/current are null for missing, else the single
row array from the following R27 query on each snapshot, for the same slot
(BLOB parameter). Independent exporter must preserve ambiguity as missing.
SELECT lower(hex(domain)),lower(hex(store_id)),lower(hex(public_key)),
       lower(hex(server_pin)),lower(hex(client_pin)),lower(hex(slot)),
       lower(hex(binding)),floor,phase,
       CASE WHEN head IS NULL THEN NULL ELSE lower(hex(head)) END
FROM installation CROSS JOIN tickets WHERE id=1 AND slot=?
No input proves trust, state continuity, authenticity, or permission.
"""
import sys


def _hold(finding, code):
    # Only fixed literals, never input data. Denial does not parse stdin.
    print('{"decision":"HOLD","state":"UNKNOWN","retry":false,"effect":false,'
          '"finding":"' + finding + '"}')
    return code


def _check(ok):
    if not ok:
        raise ValueError


def _object(pairs):
    obj = dict(pairs)
    _check(len(obj) == len(pairs))
    return obj


def _pin(value, width=32):
    _check(type(value) is str and len(value) == 2 * width)
    raw = bytes.fromhex(value)
    _check(raw.hex() == value and any(raw))
    return raw


def _row(row, slot):
    if row is None:
        return
    _check(type(row) is list and len(row) == 10)
    for i in range(7):
        _pin(row[i], 64 if i == 2 else 32)
    _check(row[3] != row[4] and row[5] == slot)
    floor, phase, head = row[7:]
    _check(type(floor) is int and 0 < floor < 2**63 - 1)
    if phase == "NEW":
        _check(head is None)
    else:
        _check(phase in ("RESERVED", "COMMITTED"))
        _pin(head)


def _review(raw):
    from hashlib import sha256
    import json
    _check(0 < len(raw) <= 4096)
    data = json.loads(raw.decode("ascii"), object_pairs_hook=_object)
    _check(type(data) is dict and data.keys() == {"project", "ticket", "before", "after"})
    # R26 respond(): FILE lane 1. Never reticket by epoch, instance or key.
    slot = sha256(b"DistillFlow/W07/continuity/1\0slot\x01" +
                  _pin(data["project"]) + _pin(data["ticket"])).hexdigest()
    old, new = data["before"], data["after"]
    _row(old, slot)
    _row(new, slot)
    if old is None or new is None:
        return "MISSING_OBSERVATION"
    if old[:5] != new[:5]:
        return "INSTALLATION_DRIFT"
    if old[6:8] != new[6:8]:
        return "SCOPE_DRIFT"
    phases = ("NEW", "RESERVED", "COMMITTED")
    if phases.index(old[8]) > phases.index(new[8]):
        return "APPARENT_REGRESSION"
    if old[8] == new[8] and old[9] != new[9]:
        return "CONFLICTING_HEAD"
    if new[8] == "NEW":
        return "APPARENT_NEW_NOT_PROOF"
    if new[8] == "RESERVED":
        return "UNRESOLVED_RESERVATION"
    return "UNTRUSTED_TERMINAL"


def main():
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
            and sys.argv[1:] == ["review"]):
        return _hold("EFFECTS_DISABLED", 77)
    try:
        finding = _review(sys.stdin.buffer.read(4097))
    except Exception:
        return _hold("INVALID_EXPORT", 65)
    return _hold(finding, 41)


if __name__ == "__main__":
    raise SystemExit(main())
