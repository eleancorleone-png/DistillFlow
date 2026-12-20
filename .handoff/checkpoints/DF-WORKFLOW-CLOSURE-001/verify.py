"""Read-only local replay. Use a complete clone with work refs and Python 3.11+."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "governance/prompt-workflow"))
import handoff
import aem002
import aem002_refresh as refresh
import aem002_pending as continuity
import strategy

BASE = "22110d5b78bf1bc638db7d46772b5098c9e6483d"
REF = sys.argv[1]
if not aem002.delta.sha(REF) or not __debug__:
    raise SystemExit("use explicit SHA and assertions")
read = lru_cache(None)(aem002.git_transport(handoff.ROOT))
task = handoff.check(REF)
assert task["status"] == "HOLD" and not task["launch_verified"]
assert set(task["missing"]) == {"cold", "self", "platform_evidence"}
print("paired projection, original checksums, retrospective-only HOLD", task["task_id"])

packet = aem002.make_packet(at=REF, read=read)
assert refresh.status_packet(packet, REF) is None, (packet["conflicts"], packet["gaps"])
pending = continuity.obligations(packet)
state = json.loads(handoff.blob(REF, handoff.PAIR[0]))
for key in ("latest_cloud_observer_component", "latest_host_isolation_probe"):
    node = state[key]
    path = ".handoff/" + node["receipt"]
    original = handoff.blob(BASE, path)
    assert original == handoff.blob(REF, path)
    assert pending[path]["sha256"] == sha256(original).hexdigest() == node["receipt_sha256"]
    record, = [x for x in packet["receipt_records"] if x["path"] == path]
    pin, = record["candidate_records"]
    assert record["assessment"] == "needs_reconciliation" and not record["completion_proven"]
    assert pin["binding"] == "matches_index" and pin["commit_status"] == "resolved"
    assert pin["recorded_branch"] == node["candidate_branch"]
    assert pin["commit"] == node["candidate_commit"]
    assert any(x["ref"] == pin["commit"] and path in x["source_receipts"]
               for x in packet["candidates"])
    handoff.git("merge-base", "--is-ancestor", pin["commit"], "origin/" + pin["recorded_branch"])
    print("bound, original, pending", record["task"], pin["commit"], pin["recorded_branch"],
          pending[path]["sha256"], record["status"])
print("pending total", len(pending), "conflicts", packet["conflicts"], "gaps", packet["gaps"])

inherited = continuity.obligations(json.loads(handoff.blob(BASE, refresh.MACHINE)))
assert all(pending[p]["sha256"] == pin["sha256"] and pending[p]["source_ref"] == pin["source_ref"]
           for p,pin in inherited.items())
print("unchanged prior obligations", len(inherited))
node = state["latest_cloud_observer_component"]
path = ".handoff/" + node["receipt"]
for case in ("wrong_branch", "wrong_task", "missing_object", "stale_next", "mutated_pending"):
    def altered(url):
        if case == "missing_object" and url.endswith("/git/commits/" + node["candidate_commit"]):
            raise OSError("unavailable")
        if url == strategy.RAW + REF + "/" + path:
            doc = json.loads(read(url))
            if case == "wrong_branch":
                doc["work_branch"] = "work/other"
            elif case == "wrong_task":
                doc["task_id"] = "OTHER"
            else:
                return read(url)
            return json.dumps(doc).encode()
        if case == "stale_next" and url == strategy.RAW + REF + "/" + handoff.PAIR[1]:
            return json.dumps(dict(json.loads(read(url)), task_id="STALE")).encode()
        if case == "mutated_pending" and url == strategy.RAW + REF + "/" + next(iter(inherited)):
            return read(url) + b" "
        return read(url)
    q = aem002.make_packet(at=REF, read=altered)
    assert refresh.status_packet(q, REF) == "PACKET_BLOCKED", case
    print("rejected in memory", case, q["conflicts"][:2], q["gaps"][:2])
