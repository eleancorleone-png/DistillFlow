"""Fixture-only comparison of self-relative Windows security descriptors.

Accepts two byte observations, not paths to open. Never authorizes access or
alters a descriptor. The caller must separately establish provenance of the
pinned expected bytes and the identity/path/canonicality observations.
"""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import re
from struct import unpack_from

HOLD = "HOLD"
EXACT = "EXACT_MATCH"
AI_ONLY = "AI_ONLY_REPRESENTATION_MATCH"
_REQUIRED = 0x8000 | 0x1000 | 0x0004  # self-relative, DACL protected/present
_AI = 0x0400
_MASK = 0x001F01FF                      # concrete file rights only
_PATH = re.compile(r"[A-Za-z]:\\df137-[0-9a-f]{32}\\sealed", re.ASCII)


@dataclass(frozen=True)
class Fixture:
    path: str
    object_id: tuple[int, int]            # volume, file ID; observation, not attestation
    ordinary_directory: bool
    no_reparse: bool
    canonical: bool


@dataclass(frozen=True)
class FixturePin:
    fixture: Fixture
    expected_sha256: str                # from separately trusted, fixed review material


def _check(ok):
    if not ok:
        raise ValueError("unsupported or unobserved fixture field")


def _sid(raw, at, limit):
    _check(at >= 20 and at + 8 <= limit and raw[at] == 1 and 1 <= raw[at + 1] <= 15)
    end = at + 8 + 4 * raw[at + 1]
    _check(end <= limit)
    return raw[at:end], end


def _descriptor(raw):
    _check(type(raw) is bytes and 20 <= len(raw) <= 4096)
    rev, reserved, control, owner, group, sacl, dacl = unpack_from("<BBHIIII", raw)
    _check(rev == 1 and reserved == 0 and control in (_REQUIRED, _REQUIRED | _AI))
    _check(sacl == 0 and all(20 <= p < len(raw) and p % 4 == 0 for p in (owner, group, dacl)))
    owner_bytes, owner_end = _sid(raw, owner, len(raw))
    group_bytes, group_end = _sid(raw, group, len(raw))
    _check(dacl + 8 <= len(raw))
    acl_rev, sbz1, size, count, sbz2 = unpack_from("<BBHHH", raw, dacl)
    end = dacl + size
    _check(acl_rev == 2 and sbz1 == sbz2 == 0 and count == 7 and dacl + 8 <= end <= len(raw))
    # Every byte must belong to a supported nonoverlapping section.
    # Refuse trailing slack, gaps or hidden sections.
    intervals = sorted(((owner, owner_end), (group, group_end), (dacl, end)))
    _check(intervals[0][0] == 20 and intervals[0][1] == intervals[1][0]
           and intervals[1][1] == intervals[2][0] and intervals[2][1] == len(raw))
    aces = []
    flags = []
    pos = dacl + 8
    for _ in range(count):
        _check(pos + 16 <= end)
        kind, inherit, length, mask = unpack_from("<BBHI", raw, pos)
        _check(kind == 0 and inherit in (0, 3, 9) and 0 < mask and not mask & ~_MASK)
        ace_end = pos + length
        _check(pos + 16 <= ace_end <= end and length % 4 == 0)
        _check(_sid(raw, pos + 8, ace_end)[1] == ace_end)
        aces.append(raw[pos:ace_end])
        flags.append(inherit)
        pos = ace_end
    _check(pos == end and len(set(aces)) == count)
    _check(Counter(flags) == {3: 3, 0: 2, 9: 2})
    return control, owner_bytes, group_bytes, tuple(aces)


def _fixture(item):
    _check(type(item) is Fixture and type(item.path) is str and _PATH.fullmatch(item.path))
    _check(item.ordinary_directory is True and item.no_reparse is True and item.canonical is True)
    _check(type(item.object_id) is tuple and len(item.object_id) == 2
           and all(type(i) is int and 0 < i < 1 << 128 for i in item.object_id))


def compare(expected, actual, expected_fixture, actual_fixture, pin):
    """Classify the caller's independently pinned 137-type fixture; no authority claim."""
    try:
        _check(type(pin) is FixturePin and type(pin.expected_sha256) is str
               and re.fullmatch(r"[a-f0-9]{64}", pin.expected_sha256))
        _fixture(pin.fixture)
        _fixture(expected_fixture)
        _fixture(actual_fixture)
        _check(expected_fixture == actual_fixture == pin.fixture)
        _check(type(expected) is bytes and 20 <= len(expected) <= 4096
               and sha256(expected).hexdigest() == pin.expected_sha256)
        want, seen = _descriptor(expected), _descriptor(actual)
        _check(want[0] == _REQUIRED and want[1:] == seen[1:])
        _check(expected[:2] == actual[:2] and expected[4:] == actual[4:])
        if want[0] == seen[0]:
            return EXACT
        if want[0] == _REQUIRED and seen[0] == (_REQUIRED | _AI):
            return AI_ONLY
    except (TypeError, ValueError):
        pass
    return HOLD
