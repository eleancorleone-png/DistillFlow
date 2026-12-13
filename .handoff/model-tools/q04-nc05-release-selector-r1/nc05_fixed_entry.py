"""Single NC05 fixed ordinary-account entry seam. No launcher or OS I/O.

python -B nc05_fixed_entry.py --synthetic-check
  Run one deterministic in-memory fixture through the same entry function.
python -B nc05_fixed_entry.py < descriptor.json
  Always HOLD: no native registrar, authority, or observer transport wired.

The account label, registration and grant in the fixture are synthetic.
The function never accepts them as real authority and never returns an
effect permit. There is no arbitrary operation, path, argument or callback.
"""
from hashlib import sha256
import sys

from nc05_release import FIXED, LIMIT, ROLES, canonical, select
from nc05_observer_snapshot import INPUT_SCHEMA, PIN_FIELDS, pack_snapshot

FIXTURE_SCOPE = "NC05_SYNTHETIC_FIXED_ORDINARY_ACCOUNT_ONLY"
OPERATION = "Q04-PERSONAL-CARRIER-CHAR-NC05-v1"


def _fixture():
    candidate = {
        **FIXED, "source_commit": "1" * 40, "loader_closure_digest": "2" * 64,
        "policy_digest": "3" * 64,
        "release_artifacts": [
            {"role": role, "arch": "amd64", "size": 10, "sha256": n * 64}
            for role, n in zip(ROLES, "456")
        ],
    }
    manifest = sha256(canonical(candidate)).hexdigest()
    raw_descriptor = canonical({"candidate": candidate, "review": {
        "candidate_sha256": manifest, "review_digest": "7" * 64,
    }})
    source = sha256(FIXTURE_SCOPE.encode("ascii")).hexdigest()
    attempt = sha256(b"NC05_SYNTHETIC_FIXED_ATTEMPT_ONLY").hexdigest()
    pins = dict(zip(PIN_FIELDS, (source, attempt, manifest)))
    registration = canonical({
        "kind": "synthetic_registration_only", "scope": FIXTURE_SCOPE,
        "operation": OPERATION, "account": "ordinary_account_fixture_label",
        "pins": pins,
    })
    grant = canonical({
        "kind": "synthetic_grant_only", "scope": FIXTURE_SCOPE,
        "operation": OPERATION, "pins": pins,
        "registration_sha256": sha256(registration).hexdigest(),
        "effect_allowed": False,
    })
    snapshot = canonical({
        "schema": INPUT_SCHEMA, "pins": pins,
        "job": {"active": 0, "total": 3, "limit_terminated": 0},
        "rows": [
            {"pid": i + 51, "creation_filetime": f"{i + 10:016x}",
             "signaled": True, "exit_filetime": f"{i + 20:016x}", "exit_code": 0}
            for i in range(3)
        ],
    })
    return raw_descriptor, registration, grant, snapshot, (source, attempt, manifest)


def fixed_entry(raw_descriptor, registration=None, grant=None, snapshot=None):
    result = {"disposition": "HOLD_NO_EFFECT", "dispatch": False, "retry": False,
              "native_effects": 0, "authorization_spent": False, "qualified": False}
    if registration is None or grant is None:
        return {**result, "status": "HOLD_NO_TRUSTED_NATIVE_REGISTRATION_OR_GRANT"}
    if snapshot is None:
        return {**result, "status": "HOLD_NO_OBSERVATION"}
    expected = _fixture()
    provided = (raw_descriptor, registration, grant, snapshot)
    if any(type(a) is not bytes or a != b for a, b in zip(provided, expected[:4])):
        return {**result, "status": "HOLD_OUTSIDE_FIXED_SYNTHETIC_SCOPE"}

    selection = select(raw_descriptor)
    if (selection["descriptor"] != "shape_only" or
            selection["candidate_sha256"] != expected[4][2]):
        return {**result, "status": "HOLD_DESCRIPTOR"}
    status, envelope = pack_snapshot(snapshot, expected[4])
    if status != "HOLD_REVIEW_ONLY" or type(envelope) is not bytes:
        return {**result, "status": "HOLD_SNAPSHOT"}
    return {**result, "status": "HOLD_SYNTHETIC_BRIDGE_ONLY",
            "private_candidate_sha256": sha256(envelope).hexdigest()}


def main():
    if sys.argv[1:] == ["--synthetic-check"]:
        result = fixed_entry(*_fixture()[:4])
    elif len(sys.argv) == 1:
        try:
            raw = sys.stdin.buffer.read(LIMIT + 1)
        except OSError:
            raw = b""
        result = fixed_entry(raw)
    else:
        # No other flags select a task, executable, input, or account.
        result = fixed_entry(b"")
    print(canonical(result).decode("ascii"))
    return 2  # Held in all cases, including the expected synthetic result.


if __name__ == "__main__":
    sys.exit(main())
