"""DF-AEM-002 historical replay and retrieval benchmark. No model or mutable HEAD reads.

Run next to aem002.py: python replay_aem002.py [--case r49|pre_r53|executed_r53]
Optional --git-dir uses an existing trusted Git mirror. --snapshot uses JSON
{URL: response_text_or_null} captured from fixed public GitHub GETs. A missing snapshot key is not a successful empty response.
Metrics exclude baseline source setup; no Token, latency, or cost is inferred.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType
from urllib.parse import urlsplit

import aem002
import strategy

REPO = "eleancorleone-png/DistillFlow"
TOOL = ".handoff/model-tools/df-aem-001/r1/"
LEGACY_REF = "ceb34512d520c2aa677f9ec45544f9c6c8f59a8c"
R53_TASK = "DF6-W07-Q04-PERSONAL-PROTECTED-RECEIPT-INTEGRATION-053"
R53_SOURCE = "249129c1b57a0bec1e69387924476e08b9c880bb"
R53_RECEIPT = ".handoff/checkpoints/" + R53_TASK + "/integration-receipt.json"
R53_PROMPT = ".handoff/checkpoints/" + R53_TASK + "/execution-prompt.md"
AEM1_RECEIPT = ".handoff/checkpoints/DF-AEM-STRATEGY-001/receipt.json"
SAMPLES = {
    "r49": ("fcb665ce10bf503e0624ae017a6d399f7c62e610",
            "a561c4428717de3fbe0cfcd6a2f14b1c3d524f82",
            "DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049"),
    "pre_r53": ("a40cbfc6c8b647933930c2a75371140d1f3c7b09",
                LEGACY_REF,
                "DF6-W07-RETAINED-RECEIPT-RECONCILIATION-052"),
    "executed_r53": (LEGACY_REF, "5dce7a13efa6ce7840764b1238dce6e188ec64de", R53_TASK),
}


def baseline(transport):
    url = f"https://raw.githubusercontent.com/{REPO}/{LEGACY_REF}/{TOOL}strategy.py"
    obj = ModuleType("_strategy_legacy")
    src = transport(url)
    digest = hashlib.sha256(src).hexdigest()
    expected = "7616730dd213e5354c394ce7a4fafcb42179e987b3f2e728acf6630699aca6cb"
    if digest != expected:
        raise ValueError("old strategy SHA-256 differs from its historical receipt")
    exec(compile(src, url, "exec"), obj.__dict__)
    return obj


class Meter:
    def __init__(self, transport):
        self.transport = transport
        self.calls = Counter()
        self.responses = []
        self.unavailable = set()

    def __call__(self, url):
        dest = urlsplit(url)
        if dest.hostname not in ("api.github.com", "raw.githubusercontent.com") or \
                "/git/ref/" in dest.path or "/git/refs/" in dest.path or \
                "/branches" in dest.path:
            raise AssertionError(f"snapshot replay may not contact this endpoint: {url}")
        self.calls[url] += 1
        try:
            data = self.transport(url)
        except (ValueError, OSError):
            self.unavailable.add(url)
            raise
        self.responses.append((url, len(data), hashlib.sha256(data).hexdigest()))
        return data

    def observed(self, packet):
        def measure(key):
            unique = {}
            for row in self.responses:
                unique[row[key]] = row[1]
            return sum(unique.values())
        wire = sum(row[1] for row in self.responses)
        body = (json.dumps(packet, ensure_ascii=False, indent=2) + "\n").encode()
        sources = packet.get("read_manifest", [])
        return {
            "reader_requests": self.calls.total(),
            "distinct_request_urls": len(self.calls),
            "repeated_request_attempts": self.calls.total() - len(self.calls),
            "response_body_bytes": wire,
            "same_url_repeated_body_bytes": wire - measure(0),
            "identical_content_repeated_body_bytes": wire - measure(2),
            "failed_read_urls": sorted(self.unavailable),
            "json_output_bytes": len(body),
            "read_source_count": sum(row.get("status") == "fetched" for row in sources),
            "indexed_not_read_count": sum(row.get("status") == "indexed_not_read" for row in sources),
            "token_usage": None,
        }


def verify(name, before, after, meter):
    base, head, task = SAMPLES[name]
    checks = {}
    def check(label, yes):
        checks[label] = bool(yes)
    def manifest(path, rev=None, status="fetched"):
        return next((row for row in after["read_manifest"]
                     if row["path"] == path and (rev is None or row["ref"] == rev)
                     and row.get("status") == status), None)
    def receipt(path):
        return next((r for r in after["receipts"] if r["path"] == path), {})
    def candidate(ref):
        return next((r for r in after["candidates"] if r["ref"] == ref), {})

    check("head_and_base_fixed", after["head"] == head and after["base"] == base)
    check("expected_current_task", after["current"].get("task_id") == task)
    check("state_handoff_agents_actually_fetched",
          all(manifest(".handoff/" + p, head) for p in ("STATE.json", "NEXT_TASK.json", "AGENTS.md")))
    check("execution_never_authorized_by_packet", not after["execution_authorized"])
    check("delta_collected", after["delta"]["status"] == "compared")
    check("first_pass_does_not_show_advice_bodies", after["phase"] == "independent_first"
          and not after["coverage"]["advice_revealed"] and not any(
              "execution-prompt" in k or "conditional-handoff" in k or k == "previous_advice"
              for k in after["originals"]))
    check("metrics_count_post_transport_exactly", after.get("measurements", {}).get("requests") == meter.calls.total() and
          after.get("measurements", {}).get("response_bytes") == sum(row[1] for row in meter.responses))
    later = (R53_SOURCE, SAMPLES["executed_r53"][1]) if name != "executed_r53" else ()
    all_rev = set(row["ref"] for row in after["read_manifest"])
    check("not_later_candidate_or_snapshot", not all_rev.intersection(later) and not any(candidate(v) for v in later)
          and not any(v in url for url in meter.calls for v in later))
    rr = receipt(".handoff/checkpoints/" + task + "/integration-receipt.json")
    check("actual_task_receipt_used", rr.get("task") == task and rr.get("assessment") in ("source_bound_report", "needs_reconciliation", "identity_bound_only"))
    if name == "r49":
        serialized = json.dumps(after, ensure_ascii=False)
        check("historical_c_drift_flagged", ("clause_C_pin" in after["conflicts"]
             or '"2.2"' in serialized and '"2.5"' in serialized and "drift" in serialized.lower()))
        check("r49_without_rt_run_or_acceptance", after["current"].get("formal_W07_acceptance_delta") == 0
              and after["current"].get("owner_trial_authorization", {}).get("run_dispatched") is False)
        check("historic_reusable_asset_link", any("df_tool_registry/catalog/" in row["path"]
              for row in after["read_manifest"]) or
              any(row.get("ref", "").startswith("b67df3bb") and row.get("sources")
                  for row in after["candidates"]))
    elif name == "pre_r53":
        check("r53_prompt_exists_as_document", manifest(R53_PROMPT) is not None)
        check("r53_execution_not_claimed", not receipt(R53_RECEIPT) and not candidate(R53_SOURCE))
        check("real_plain_receipt_content_read", manifest(AEM1_RECEIPT, head) is not None and
              receipt(AEM1_RECEIPT).get("task") == "DF-AEM-STRATEGY-001")
        check("plain_receipt_genuinely_omitted_before", not any(r.get("path") == AEM1_RECEIPT and
              r.get("status") == "fetched" for r in before["read_manifest"]))
        check("identical_pinned_prompt_no_false_rewrite", "prompt_changed_since_pin" not in after["conflicts"])
        check("pre_r53_r52_candidate_retained", bool(candidate("3faa67ff20cdd0418ddb9d7879d2eccddb412230")))
    else:
        f = rr.get("facts", {})
        check("r53_consistent_candidate_at_archive", candidate(R53_SOURCE).get("commit_status") == "object_verified"
              and f.get("candidate", {}).get("commit") == R53_SOURCE)
        check("r53_bounded_synthetic_only", f.get("verification", {}).get("synthetic") is True
              and f.get("verification", {}).get("passed") == 20
              and f.get("verification", {}).get("original_windows_rerun") is False)
        check("r53_remains_unqualified", f.get("formal", {}).get("qualification") is False and
              f.get("formal", {}).get("accepted") is False and
              f.get("formal", {}).get("formal_acceptance_delta") == 0 and
              f.get("formal", {}).get("OD02_unused") is True)
        check("old_candidate_false_conflict_removed", "candidate_binding" in before["conflicts"]
              and "candidate_binding" not in after["conflicts"])
        check("immutable_sdk_source_available", any(manifest("distillflow/verify.py", R53_SOURCE, status)
              for status in ("fetched", "indexed_not_read")))
    return checks


def run(name, transport, legacy, full):
    base, head, _ = SAMPLES[name]
    old_meter, new_meter = Meter(transport), Meter(transport)
    before = legacy.packet(head, base, full=full, reveal=False, read=old_meter)
    after = aem002.make_packet(at=head, base=base, mode="full" if full else "brief", read=new_meter)
    before_paths = {(r["ref"],r["path"]) for r in before["read_manifest"] if r.get("status") == "fetched"}
    after_paths = {(r["ref"],r["path"]) for r in after["read_manifest"] if r.get("status") == "fetched"}
    tested = verify(name, before, after, new_meter)
    return dict(
        case=name, mode="full" if full else "brief",
        head=head, base=base, checks=tested, passed=all(tested.values()),
        before=old_meter.observed(before), after={**new_meter.observed(after),
            "markdown_output_bytes": len(aem002.markdown(after).encode("utf-8"))},
        before_conflicts=before["conflicts"], after_conflicts=after["conflicts"],
        new_read_sources=[f"{rev}:{path}" for rev,path in sorted(after_paths - before_paths)],
        earlier_only_sources=[f"{rev}:{path}" for rev,path in sorted(before_paths - after_paths)],
        same_read_sources=len(after_paths & before_paths),
    )


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--case", action="append", choices=SAMPLES)
    p.add_argument("--mode", choices=("brief", "full", "both"), default="brief")
    route = p.add_mutually_exclusive_group()
    route.add_argument("--snapshot", type=Path, help="optional local snapshot of public GET responses")
    route.add_argument("--git-dir", type=Path, help="existing trusted git mirror or checkout")
    p.add_argument("--jobs", type=int, choices=(1, 2, 3), default=3)
    args = p.parse_args()
    if args.snapshot:
        fixtures = json.loads(args.snapshot.read_text(encoding="utf-8"))
        def transport(url):
            entry = fixtures.get(url)
            if not isinstance(entry, str):
                raise FileNotFoundError(url)
            return entry.encode("utf-8")
    elif args.git_dir:
        transport = aem002.git_transport(args.git_dir)
    else:
        transport = strategy.get
    legacy = baseline(transport)
    cases = [(n,f) for n in (args.case or SAMPLES) for f in
             ((False,True) if args.mode=="both" else (args.mode=="full",))]
    with ThreadPoolExecutor(max_workers=args.jobs) as workers:
        rows = list(workers.map(lambda af: run(af[0], transport, legacy, af[1]), cases))
    print(json.dumps({
        "baseline_strategy_commit": LEGACY_REF,
        "transport": ("fixed_public_GitHub_response_snapshot" if args.snapshot else
                      "trusted_git_mirror" if args.git_dir else "pinned_public_GitHub"),
        "metrics_limit": "Payload bytes, not network transport byte totals or model token use. No model sessions.",
        "cases": rows,
    }, ensure_ascii=False, indent=2))
    return 0 if all(row["passed"] for row in rows) else 2


if __name__ == "__main__":
    sys.exit(main())
