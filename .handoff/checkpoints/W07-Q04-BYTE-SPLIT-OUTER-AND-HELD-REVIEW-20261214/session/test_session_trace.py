import unittest
import session_trace as s


def trace(*events):
    return tuple((event, *s.OWNER) for event in events)


FULL = trace("enter_owned", *s.CHECKS, *s.TAIL, "leave_recorded")


class Ownership(unittest.TestCase):
    def check(self, rows, reason):
        self.assertEqual(s.inspect(rows), dict(decision="HOLD", reason=reason,
            authority=False, dispatch=False, cleanup=False, retry=False,
            verified=False, registration=False))

    def test_full_repeated_never_grants(self):
        for _ in range(2):
            self.check(FULL, "fixed_shape_only")

    def test_owner_at_every_cut_including_void_calls(self):
        for cut in range(7):
            for field in range(1, 7):
                rows = list(FULL)
                row = list(rows[cut])
                row[field] += "-stale"
                rows[cut] = tuple(row)
                self.check(tuple(rows), "owner_mismatch")

    def test_denial_is_terminal(self):
        deny = trace("enter_failed_no_lease")
        self.check(deny, "denial_shape_only")
        self.check(deny + FULL[-1:], "bad_enter")
        self.check(trace("enter_failed_lease_retained"), "bad_enter")

    def test_early_return_still_leaves(self):
        for end in range(1, 5):
            self.check(FULL[:end] + FULL[-1:], "early_exit_shape_only")
            self.check(FULL[:end], "missing_or_stale_leave")

    def test_reentry_or_duplicate_leave(self):
        self.check(FULL[:1]*2 + FULL[-1:], "inconsistent_order")
        self.check(FULL[:1] + FULL[-1:]*2, "inconsistent_order")
        self.check(FULL[-1:], "bad_enter")
        self.check(FULL + FULL, "shape")

    def test_unknown_or_incomplete_effect(self):
        self.check(FULL[:-1] + trace("leave_quarantined"), "reconcile_only")
        for cut in range(1, 6):
            self.check(FULL[:cut] + FULL[cut+1:], "inconsistent_order")
        self.check(FULL[:-1], "missing_or_stale_leave")

    def test_non_fixture(self):
        for rows in (None, [], (), ((),), ((0, *s.OWNER),), (("x"*49, *s.OWNER),)):
            self.check(rows, "shape")
