"""Deterministic, entirely synthetic windows-descriptor fixtures; no host ACL reads."""
from dataclasses import replace
from struct import pack
import unittest

from df139_acl_comparator import AI_ONLY, EXACT, HOLD, Fixture, FixturePin, compare


def sid(n):
    return b"\1\1\0\0\0\0\0\5" + pack("<I", n)


def ace(n, flags, mask=0x120089, kind=0):
    payload = pack("<I", mask) + sid(n)
    return pack("<BBH", kind, flags, len(payload) + 4) + payload


ACES = (ace(10, 3), ace(11, 3), ace(12, 3), ace(13, 0),
        ace(13, 9, 0x1F01FF), ace(14, 0), ace(14, 9))
FIXED = Fixture("C:\\df137-" + "a" * 32 + "\\sealed", (123, 456), True, True, True)
PIN = FixturePin(FIXED, "efd9b64158775c883ad0d7eccae23c381b54560da73b799cbba4277c3695a84c")


def descriptor(control=0x9004, owner=10, group=20, entries=ACES,
               revision=1, acl_revision=2, swapped_layout=False):
    dacl_body = b"".join(entries)
    acl = pack("<BBHHH", acl_revision, 0, len(dacl_body) + 8, len(entries), 0)
    first, second = (group, owner) if swapped_layout else (owner, group)
    owner_pos, group_pos = (32, 20) if swapped_layout else (20, 32)
    return (pack("<BBHIIII", revision, 0, control, owner_pos, group_pos, 0, 44)
            + sid(first) + sid(second) + acl + dacl_body)


def splice(blob, at, new):
    return blob[:at] + new + blob[at + len(new):]


class Compare(unittest.TestCase):
    def test_fixed_positive_exact_and_directional_ai(self):
        self.assertEqual(compare(descriptor(), descriptor(), FIXED, FIXED, PIN), EXACT)
        self.assertEqual(compare(descriptor(), descriptor(0x9404), FIXED, FIXED, PIN), AI_ONLY)
        self.assertEqual(compare(descriptor(0x9404), descriptor(0x9404), FIXED, FIXED, PIN), HOLD)
        self.assertEqual(compare(descriptor(0x9404), descriptor(), FIXED, FIXED, PIN), HOLD)

    def test_control_revision_and_other_allow_ace_changes(self):
        for changes in (
            dict(control=0x9504), dict(control=0x940C), dict(control=0x1404),
            dict(control=0x9400), dict(control=0x9405), dict(control=0x9C04),
            dict(owner=8), dict(group=9), dict(revision=2), dict(acl_revision=4),
            dict(entries=ACES[::-1]), dict(entries=ACES + (ace(15, 0),)),
            dict(entries=ACES[:5] + (ACES[-1],) * 2), dict(entries=ACES[:-1]),
            dict(entries=(ace(10, 3, 0x1F01FF),) + ACES[1:]),
            dict(entries=(ace(10, 3 | 0x10),) + ACES[1:]),
            dict(entries=(ace(10, 4),) + ACES[1:]),
            dict(entries=(ace(10, 3, kind=1),) + ACES[1:]),
            dict(entries=(ace(10, 3, kind=9),) + ACES[1:]),
            dict(entries=(ace(10, 3, mask=0x80000000),) + ACES[1:]),
            dict(swapped_layout=True),
        ):
            with self.subTest(changes=tuple(changes)):
                actual = descriptor(**({"control": 0x9404} | changes))
                self.assertEqual(compare(descriptor(), actual, FIXED, FIXED, PIN), HOLD)

    def test_missing_observations_or_ambiguous_object(self):
        for other in (None, replace(FIXED, path=FIXED.path+"\\child"),
                      replace(FIXED, object_id=(123, 992)), replace(FIXED, object_id=(False, 456)),
                      replace(FIXED, no_reparse=False), replace(FIXED, canonical=None),
                      replace(FIXED, ordinary_directory=False)):
            with self.subTest(other=other):
                self.assertEqual(compare(descriptor(), descriptor(0x9404), FIXED, other, PIN), HOLD)

    def test_joint_substitution_against_frozen_pin(self):
        other = replace(FIXED, path="D:" + FIXED.path[2:], object_id=(99, 1234))
        self.assertEqual(compare(descriptor(), descriptor(0x9404), other, other, PIN), HOLD)
        self.assertEqual(compare(descriptor(owner=8), descriptor(0x9404, owner=8), FIXED, FIXED, PIN), HOLD)
        self.assertEqual(compare(descriptor(), descriptor(0x9404), FIXED, FIXED, None), HOLD)
        self.assertEqual(compare(descriptor(), descriptor(0x9404), FIXED, FIXED,
                                 replace(PIN, expected_sha256="0" * 64)), HOLD)

    def test_malformed_binary_never_falls_back(self):
        b = descriptor(0x9404)
        for bad in (None, bytearray(b), b[:19], b[:-1], b+b"\0",
                    splice(b, 8, b"\0"*4), splice(b, 12, pack("<I", 44)),
                    splice(b, 16, b"\0"*4), splice(b, 16, pack("<I", 20)),
                    splice(b, 48, b"\0"*2), splice(b, 54, b"\1\0")):
            self.assertEqual(compare(descriptor(), bad, FIXED, FIXED, PIN), HOLD)


if __name__ == "__main__":
    unittest.main()
