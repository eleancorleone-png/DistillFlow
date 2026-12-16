"""Q04 R53 file-input review, for externally checked protected originals only.

This entry does not establish current time, grant validity outside the supplied
cut, ACLs, trust-root identity, custody or role independence. In particular it
must never be used to promote previously exported snapshots to current authority.
"""
import argparse
import json
import os
import stat
import sys
from pathlib import Path

from .verify import reconcile_q04

_STAGES = ("registrar.enroll", "I.grant", "E.terminal", "K.seal",
           "W.observe", "authority.tip")
_ORIGINAL_MAX = 16384  # The fixed R53 wire bound.
_MANIFEST_MAX = 65536


def _read_bounded(path, limit):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("regular file required")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError("regular file required")
        raw = f.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("invalid file size")
    return raw


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def _nonfinite(_):
    raise ValueError("not JSON")


def _json(path):
    return json.loads(_read_bounded(path, _MANIFEST_MAX).decode("utf-8"),
                      object_pairs_hook=_pairs, parse_constant=_nonfinite)


def review_files(*, expected_path, observed_path, original_paths, cutoff):
    """Join separately supplied operator pins, observed bindings and exact bytes."""
    try:
        if set(original_paths) != set(_STAGES):
            raise ValueError("invalid stage set")
        expected, observed = _json(expected_path), _json(observed_path)
        if type(observed) is not list or len(observed) != len(_STAGES):
            raise ValueError("invalid observed bindings list")
        originals = tuple((binding, _read_bounded(original_paths[stage], _ORIGINAL_MAX))
                          for stage, binding in zip(_STAGES, observed))
    except (OSError, ValueError, RecursionError):
        # Use the verifier's standard HOLD result; do not emit private paths/bytes.
        verdict = reconcile_q04(expected=None, originals=(), cutoff=cutoff)
        return dict(verdict, reason="MISSING_OR_INVALID_REVIEW_INPUT",
                    freshness_independently_verified=False,
                    review_scope="OFFLINE_COMPARISON_AT_ASSERTED_CUT")
    verdict = reconcile_q04(expected=expected, originals=originals, cutoff=cutoff)
    return dict(verdict, freshness_independently_verified=False,
                review_scope="OFFLINE_COMPARISON_AT_ASSERTED_CUT")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expected", type=Path, required=True, help="trusted pins manifest")
    p.add_argument("--observed", type=Path, required=True, help="independent observed bindings list")
    p.add_argument("--cutoff", type=int, required=True, help="externally established UTC cut; this tool cannot establish its freshness")
    opts = ("enrollment", "grant", "terminal", "seal", "observe", "tip")
    for opt in opts:
        p.add_argument("--" + opt, type=Path, required=True, help="exact original bytes")
    a = p.parse_args(argv)
    report = review_files(expected_path=a.expected, observed_path=a.observed,
                          original_paths={stage: getattr(a, opt) for stage, opt in zip(_STAGES, opts)},
                          cutoff=a.cutoff)
    json.dump(report, sys.stdout, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if report["status"] == "MATCHED_FOR_REVIEW_ONLY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
