"""Import protected E/K/W file originals into the fixed R54 live review.

Call from the independently controlled authority lane only. R54 advances its
own serialized clock watermark; original files are only read. The caller must
establish current controller identity, effective ACLs, original provenance and
continuity outside this adapter. The callback is not atomic Windows same-object proof. Frames that reach R54
may update its watermark even when the verdict is HOLD.
No enroll, retry, dispatch or source minting.
"""
import hashlib

from .q04_future_authority import AuthorityHold, FutureAuthority
from .q04_review_cli import _ORIGINAL_MAX, _json, _read_bounded
from .verify import _binding, reconcile_q04

_STAGES = ("E.terminal", "K.seal", "W.observe")


def _hold(reason):
    verdict = reconcile_q04(expected=None, originals=(), cutoff=None)
    return dict(verdict, reason=reason, continuity_independently_verified=False,
                review_scope="CONTROLLER_LIVE_REVIEW_ONLY")


def review_current_files(*, authority_path, registration_sha256, clock,
                         confirm_current_store, expected_path, observed_path,
                         original_paths):
    """Use separately retained E/K/W pins, observed bindings, and raw bytes.

    The protected operator provides a store-continuity check keyed to that
    authority path and its separately retained registration digest. An
    affirmative callback allows an intact-store review but is not evidence of
    role eligibility or rollback resistance. On known or uncertain restoration
    it must fail unless an independent current-state source has resolved it.
    The clock must be provided by the protected controller, not a file packet.
    """
    try:
        if set(original_paths) != set(_STAGES):
            return _hold("MISSING_OR_INVALID_EKW_INPUT")
        expected, observed = _json(expected_path), _json(observed_path)
        if (type(expected) is not list or type(observed) is not list
                or len(expected) != 3 or expected != observed
                or any(not _binding(pin) or pin.get("stage") != stage
                       for pin, stage in zip(expected, _STAGES))):
            return _hold("MISSING_OR_INVALID_EKW_INPUT")
        originals = tuple((binding, _read_bounded(original_paths[stage], _ORIGINAL_MAX))
                          for stage, binding in zip(_STAGES, observed))
        if any(len(raw) != binding["size"] or hashlib.sha256(raw).hexdigest() != binding["sha256"]
               for binding, raw in originals):
            return _hold("MISSING_OR_INVALID_EKW_INPUT")
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        return _hold("MISSING_OR_INVALID_EKW_INPUT")
    try:
        if confirm_current_store(authority_path, registration_sha256) is not True:
            return _hold("CONTROLLER_CONTINUITY_UNPROVEN")
    except Exception:
        return _hold("CONTROLLER_CONTINUITY_UNPROVEN")
    try:
        store = FutureAuthority.open(authority_path, registration_sha256=registration_sha256,
                                     clock=clock)
        report = store.review(pins=expected, originals=originals)
    except (AuthorityHold, TypeError, AttributeError, ValueError, OSError):
        return _hold("CONTROLLER_UNAVAILABLE")
    return dict(report, continuity_independently_verified=False,
                review_scope="CONTROLLER_LIVE_REVIEW_ONLY")
