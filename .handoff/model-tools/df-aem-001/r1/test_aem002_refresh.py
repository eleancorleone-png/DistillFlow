"""Unit controls for the DF-AEM-002-R1 fixed archive refresh interface."""
from copy import deepcopy
import unittest

import aem002_refresh as r

BASE, ORIGINAL, SUB, PUB, OTHER, IMPL = (s * 40 for s in "abcdef")


def fixed_packet(source, base):
    return {"head": source, "base": base, "schema": "DF-AEM-002/1.0",
            "phase": "independent_first", "execution_authorized": False, "originals": {},
            "private_sources": {"prd": {"status": "not_in_public_packet", "embedded": False}},
            "diagnostics": [], "conflicts": [], "gaps": [],
            "governance": {"blocking": False, "patch": []}, "delta": {"status": "compared"}}


def state(ver):
    return r.encode({"global_state": {"baseline": {"governance": {
        "current_clause_C": {"version": ver, "ref": IMPL,
                             "path": ".handoff/governance/prompt-generation-policy.md"},
        "current_clause_F": {"version": "F.1–F.9", "ref": IMPL,
                             "path": ".handoff/governance/global-awareness-and-direction-calibration-policy.md"}}}},
        "historical": "unchanged"})


class Tests(unittest.TestCase):
    def setUp(self):
        self.files = {}
        self.current = ORIGINAL
        self.changes = {(BASE, ORIGINAL): (True, [".handoff/checkpoints/owner/receipt.json"]),
                        (BASE, SUB): (True, [".handoff/checkpoints/owner/receipt.json", ".handoff/AGENTS.md"]),
                        (ORIGINAL, SUB): (True, [".handoff/AGENTS.md"])}
        self.collect_calls = 0
        self.gov_status = "NO_CHANGE"
        self.gov = {}
        self.mutate = lambda doc: None

    def read(self, ref, path):
        if (ref, path) not in self.files:
            raise FileNotFoundError(path)
        return self.files[ref, path]

    def compare(self, base, tip):
        return self.changes[(base, tip)]

    def govplan(self, ref, head):
        if head() != ref:
            return {"status": "HEAD_MOVED"}
        return {"status": self.gov_status, **self.gov}

    def collect(self, source, base):
        self.collect_calls += 1
        packet = fixed_packet(source, base)
        self.mutate(packet)
        return packet

    def prepare(self, **kw):
        options = dict(expected_head=self.current, source=self.current, implementation=IMPL,
                       fingerprint=None, head=lambda: self.current, read=self.read,
                       compare=self.compare, collect=self.collect, render=lambda p: "facts\n",
                       governance_plan=self.govplan, bootstrap_base=BASE)
        options.update(kw)
        del options["fingerprint"]
        return r.prepare(**options)

    def after_publication(self):
        proposal = self.prepare()
        self.assertEqual(proposal["status"], "READY_TO_ARCHIVE")
        for p, body in proposal["files"].items():
            self.files[PUB, p] = body
        self.changes[ORIGINAL, PUB] = True, list(r.MANAGED)
        self.current = PUB
        return proposal

    def test_real_input_ready_and_fixed_readback(self):
        proposal = self.after_publication()
        self.assertEqual(set(proposal["files"]), r.MANAGED)
        self.assertTrue(r.verify_publication(proposal, PUB, head=lambda:self.current,
                                            read=self.read, compare=self.compare))
        self.files[PUB,r.PHONE] = "changed"
        self.assertFalse(r.verify_publication(proposal, PUB, head=lambda:self.current,
                                             read=self.read, compare=self.compare))

    def test_generated_only_is_idempotent(self):
        self.after_publication()
        self.assertEqual(self.prepare()["status"], "NO_RELEVANT_CHANGE")
        self.assertEqual(self.collect_calls, 1)
        result = r.freshness(lambda:self.current, self.read, self.compare, lambda *_: PUB)
        self.assertEqual((result["status"], result["coverage_commit"], result["publication_commit"]),
                         ("COVERED_EXCEPT_VERIFIED_PUBLICATION", ORIGINAL, PUB))

    def test_infra_input_refreshes_without_asserting_new_product_outcome(self):
        self.after_publication()
        p = ".handoff/checkpoints/DF-AEM-XYZ/receipt.json"
        self.changes[PUB, SUB] = True, [p]
        self.changes[ORIGINAL, SUB] = True, [*r.MANAGED, p]
        for dest in r.MANAGED:
            self.files[SUB, dest] = self.files[PUB, dest]
        result = self.prepare(source=SUB)
        self.assertEqual(result["status"], "READY_TO_ARCHIVE")
        self.assertEqual(result["changed"]["infrastructure_or_tool_evidence"], [p])
        self.assertNotIn("engineering_archive_evidence", result["changed"])
        self.assertFalse(result["execution_authorized"])

    def test_rename_source_is_material_even_if_the_destination_is_generated(self):
        self.after_publication()
        self.changes[PUB,SUB] = True, [r.PHONE, ".handoff/AGENTS.md"]
        self.changes[ORIGINAL,SUB] = True, [r.PHONE, ".handoff/AGENTS.md"]
        self.assertEqual(self.prepare(source=SUB)["status"], "READY_TO_ARCHIVE")

    def test_previous_unreadable_and_payload_tamper_both_hold(self):
        self.after_publication()
        self.files[PUB,r.MACHINE] = "{}"
        result=self.prepare()
        self.assertEqual(result["status"], "SOURCE_OR_DELTA_UNVERIFIED")
        self.assertEqual(result["files"], {})

    def test_concurrent_head_change_abandons_plan(self):
        def mutate(_):
            self.current = OTHER
        self.mutate = mutate
        self.assertEqual(self.prepare()["status"], "HEAD_MOVED_OR_UNVERIFIED")

    def test_incomplete_or_forked_comparison_holds(self):
        self.changes[ORIGINAL,SUB] = False, [".handoff/AGENTS.md"]
        self.assertEqual(self.prepare(source=SUB)["status"], "SOURCE_OR_DELTA_UNVERIFIED")
        self.assertEqual(self.collect_calls, 0)

    def test_clear_mirror_sync_can_be_staged_but_not_misrepresented(self):
        self.files[ORIGINAL, r.STATE] = state("2.4")
        self.gov_status = "READY_FOR_REVIEWED_CAS"
        self.gov = {"path":r.STATE, "expected_sha256":r.digest(state("2.4")),
                    "updated_text":state("2.5"), "diff":"reviewable mirror diff"}
        result = self.prepare()
        self.assertEqual(result["status"], "GOVERNANCE_SYNC_REQUIRED")
        self.assertEqual(result["files"], {})
        self.assertEqual(result["state_text"], state("2.5"))
        self.gov["updated_text"] = state("2.5").replace("unchanged", "tampered")
        self.assertEqual(self.prepare()["status"], "GOVERNANCE_PLAN_MISMATCH")
        self.gov_status = "AUTHORITY_HOLD"
        self.assertEqual(self.prepare()["status"], "GOVERNANCE_HOLD")

    def test_required_vs_advisory(self):
        self.mutate = lambda p:p.update(diagnostics=[{"code":"missing-historical", "severity":"advisory"}],
                                       gaps=["missing-historical"])
        self.assertEqual(self.prepare()["status"], "READY_TO_ARCHIVE")
        self.mutate = lambda p:p.update(diagnostics=[{"code":"missing-authorization", "severity":"blocking"}])
        self.assertEqual(self.prepare()["status"], "PACKET_BLOCKED")

    def test_compare_or_private_fields_never_publish(self):
        self.mutate = lambda p:p.update(phase="compare")
        self.assertEqual(self.prepare()["status"], "PUBLIC_PACKET_BOUNDARY")
        self.mutate = lambda p:p["private_sources"]["prd"].update(text="private bytes")
        self.assertEqual(self.prepare()["status"], "PUBLIC_PACKET_BOUNDARY")

    def test_staleness_detects_engineering_change(self):
        self.after_publication()
        self.changes[ORIGINAL,SUB] = True, [*r.MANAGED, ".handoff/checkpoints/owner/receipt.json"]
        self.changes[PUB,SUB] = True, [".handoff/checkpoints/owner/receipt.json"]
        for p in r.MANAGED:
            self.files[SUB,p] = self.files[PUB,p]
        self.current = SUB
        result = r.freshness(lambda:self.current, self.read, self.compare, lambda *_: PUB)
        self.assertEqual(result["status"], "CHANGED_SINCE_COVERAGE")
        self.assertEqual(result["publication_commit"], PUB)

    def test_requires_explicit_bootstrap_base(self):
        self.assertEqual(self.prepare(bootstrap_base=None)["status"], "BOOTSTRAP_BASE_REQUIRED")


if __name__ == "__main__":
    unittest.main()
