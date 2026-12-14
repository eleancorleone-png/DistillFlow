"""Join two local SQLite fixtures for a lost-ACK diagnosis. Never a grant.

Supply the existing nc05_consume.py on the import path. This adapter only
accepts the *test* store names inside the same isolated scratch directory.
The explicit pair reference binds a previously frozen fixture request to its
issuer-side inputs. It is neither a signature nor an authenticated lineage.
No digest or path is released by reconcile_pair. A local overlap is not an
independently verified history cut, OS terminal, receipt or absence proof.
"""
from hashlib import sha256
import json
from pathlib import Path
import stat

from admission_journal import SyntheticJournal, _rollback_header, _wire
import nc05_consume as issuer


def fixture_pair_reference(outer, pins):
    """Compute *before* exercising the synthetic attempt; preserve separately.

    Bind the whole canonical outer request (including lineage and request)
    and #17 binding (including grant hash, role pins, generation and window).
    Do not equate a request digest to a grant digest or synthesize one from
    the other. The caller must supply the original reference on readback.
    """
    wire = _wire(outer)
    binding = issuer._binding(pins)
    return sha256(b"Q04.outer-issuer.fixture.v1\0" + binding + wire.encode("ascii")).digest()


def _hold(reason, outer=None, inner=None):
    return dict(state="HOLD", history="UNKNOWN", reason=reason,
                outer_phase=outer, issuer_state=inner, authority=False,
                dispatch=False, retry=False, qualification=False,
                permits_registration=False, listener_allowed=False)


def reconcile_pair(scratch, outer, store, pins, expected_reference):
    """Read existing fixture files without provisioning, writing or consuming."""
    try:
        if (not isinstance(scratch, Path) or type(store) is not issuer.StorePin
                or type(expected_reference) is not bytes or len(expected_reference) != 32):
            return _hold("PAIR_INPUT")
        wire = _wire(outer)
        captured = json.loads(wire)
        if fixture_pair_reference(captured, pins) != expected_reference:
            return _hold("PAIR_REFERENCE_MISMATCH")
        for key, field in (("boot", "host_epoch"), ("registration", "registration"),
                           ("release", "release"), ("attempt", "attempt")):
            if captured[key] != getattr(pins, field).hex():
                return _hold("PAIR_SCOPE_MISMATCH")

        # Deliberately no general-purpose source selector. These local checks
        # are not a platform custody boundary or a defense against rollback.
        root = scratch.resolve(strict=True)
        if store.path != str(root / "synthetic.sqlite"):
            return _hold("PAIR_FIXTURE_STORE")
        journal = SyntheticJournal(root)
        for path in (journal._path, Path(store.path)):
            st = path.lstat()
            if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
                    or path.resolve(strict=True) != path):
                return _hold("PAIR_FIXTURE_STORE")
        with journal._read_marker(wire, paired=True) as marker:
            if marker["phase"] is None:
                return _hold(marker["reason"])
            # #17 validates its pinned file identity, binding, generation
            # and receipt. This is its existing read-only operation, not
            # consume/revoke. The outer read lock is still held here.
            try:
                pinned_path = issuer._path(store)
            except (ValueError, OSError, RuntimeError):
                return _hold("ISSUER_UNRESOLVED", marker["phase"])
            if not _rollback_header(pinned_path):
                return _hold("ISSUER_UNRESOLVED", marker["phase"])
            status = issuer.reconcile(store, pins)
            state = status["state"]
            if state not in {"HOLD_READY", "HOLD_PENDING", "HOLD_CONSUMED",
                             "HOLD_READY_REVOKED", "HOLD_PENDING_REVOKED",
                             "HOLD_CONSUMED_REVOKED"}:
                return _hold("ISSUER_UNRESOLVED", marker["phase"])
            return _hold("LOCAL_PAIR_READBACK_ONLY", marker["phase"], state)
    except Exception:
        # Missing, busy or malformed inputs never initiate recovery/replay.
        return _hold("PAIR_UNAVAILABLE")
