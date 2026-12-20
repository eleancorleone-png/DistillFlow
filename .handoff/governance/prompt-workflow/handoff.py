"""DF-PROMPT-WORKFLOW-001: project fixed checkpoint evidence into the existing pair.

All reads use exact Git objects. 'sync' only edits a clean local pair. Publish
both together through the existing archive CAS. No model or run dispatch.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / ".handoff/model-tools/df-aem-001/r1"))
import aem002_delta as delta

PAIR = (".handoff/STATE.json", ".handoff/NEXT_TASK.json")
TEMPLATE = ".handoff/governance/prompt-workflow/prompt-template.md"
ORDINARY_SCOPES = frozenset(("bounded_readonly_comparator", "synthetic_readonly_diagnostic",
                             "synthetic_offline_product_development"))


def review_admission(missing, choice, roles=None, read=None):
    """Opt-in for bounded development only; never a grant or attestation."""
    if not choice or choice.get("review_admission") is None:
        return missing, None
    admission = choice["review_admission"]
    require(isinstance(admission, dict) and set(admission) ==
            {"profile", "task_id", "data", "effects", "reviewer", "prompt_sha256", "review_sha256"}
            and admission["profile"] == "ordinary_synthetic_development"
            and admission["task_id"] == choice["task_id"]
            and admission["data"] == "synthetic_only"
            and admission["effects"] == "isolated_ci_or_local_synthetic_tests_only"
            and roles is not None and read is not None and roles.get("review") and roles.get("final")
            and admission["reviewer"] == roles["review"]["seat"]
            and admission["prompt_sha256"] == digest(read(roles["final"]["file"]))
            and admission["review_sha256"] == digest(read(roles["review"]["file"]))
            and choice.get("scope") in ORDINARY_SCOPES
            and choice.get("owner_required") is False and choice.get("blockers") == [],
            "ordinary development classification conflict")
    return [key for key in missing if key != "platform_evidence"], admission["profile"]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=os.environ.get("DF_ARCHIVE_MIRROR", ROOT), timeout=60)


def blob(ref, path):
    require(delta.sha(ref) and delta.repo_path(path), "unbound Git source")
    raw = git("show", ref + ":" + path)
    require(raw.strip() and len(raw) <= 2_000_000, "empty/oversize " + path)
    return raw


def digest(raw):
    return sha256(raw).hexdigest()


def read_receipt(ref, path, ident):
    path = delta.checkpoint_path(path)
    require(path and delta.RECEIPT.fullmatch(path), "unexpected receipt path")
    raw = blob(ref, path)
    doc = delta.strict_json(raw)
    row = delta.receipt_record(path, ref, doc, expected=ident)
    require(row["assessment"] in ("identity_bound_only", "needs_reconciliation")
            and isinstance(row["status"], str) and row["status"].strip(), "invalid receipt " + path)
    statuses = {doc[k] for k in ("status", "execution_status") if k in doc}
    require(len(statuses) == 1, "missing or ambiguous execution result")
    checkpoint = path.rsplit("/", 1)[0] + "/README.md"
    result = dict(task_id=row["task"], status=row["status"], receipt=path[9:],
                  checkpoint=checkpoint[9:], receipt_sha256=digest(raw),
                  checkpoint_sha256=digest(blob(ref, checkpoint)))
    if legacy := delta.scalar_candidate(doc):
        result.update(candidate_commit=legacy[1], candidate_branch=legacy[2])
    for k in ("formal_acceptance_delta", "formal_W07_acceptance_delta", "run", "job",
              "source", "source_commit", "workflow_commit", "run_id", "job_id", "phase"):
        if k in doc and type(doc[k]) in (int, str):
            result[k] = doc[k]
    return result


def reviews(data, read):
    """Verify provenance structure only. Never authenticate platform roles by name."""
    executor = data["executor"]
    require(isinstance(executor, str) and executor.strip(), "executor missing")
    roles, hashes, missing = {}, set(), []
    for key in ("self", "cold", "retrospective", "draft", "review", "final"):
        entry = data.get(key)
        if not entry:
            if key != "retrospective":
                missing.append(key)
            continue
        seat = entry["seat"]
        require(isinstance(seat, str) and seat.strip(), "seat missing")
        seat = seat.strip().casefold()
        require((key == "self") == (seat == executor.strip().casefold()), "executor role overlap")
        raw = read(entry["file"])
        require(digest(raw.strip()) not in hashes, "duplicate assessment or prompt")
        hashes.add(digest(raw.strip()))
        roles[key] = seat
    author = roles.get("cold") or roles.get("retrospective")
    if "cold" in roles and "retrospective" in roles:
        require(roles["cold"] != roles["retrospective"], "retrospective role overlap")
    if "draft" in roles:
        require(author and roles["draft"] == author, "draft origin")
    if "review" in roles:
        require("draft" in roles and roles["review"] not in
                (roles.get("cold"), roles.get("retrospective"), roles["draft"]), "review overlap")
    if "final" in roles:
        require(roles["final"] == roles.get("review"), "unreviewed final")
    if data.get("platform_evidence"):
        require(digest(read(data["platform_evidence"]).strip()) not in hashes, "reused platform proof")
    else:
        missing.append("platform_evidence")
    require(data.get("disagreement"), "retain comparison or explicit unknown")
    return missing


def choose(options, history, prior=()):
    """Cold evaluator orders incremental value. Exclude replay and unmet prerequisites."""
    seen = {r["task_id"] for r in history.values()} | set(prior)
    for item in options:
        require(delta.TASK.fullmatch(item["task_id"]), "candidate task")
        require(isinstance(item["blockers"], list), "explicit disposition required")
        if item["blockers"] or item.get("owner_required") is not False:
            continue
        if item["task_id"] in seen and item.get("scope") != "new_offline_diagnosis":
            continue
        if not item.get("dependencies") or not all(k in history for k in item["dependencies"]):
            continue
        if all(isinstance(item.get(k), str) and item[k].strip()
               for k in ("goal", "value", "cost", "validation", "resume")):
            return item
    return None


def admission_only_change(old, new, active):
    before, after = old["candidates"], new["candidates"]
    if (len(before) != len(after)
            or {k: v for k, v in old.items() if k != "candidates"} !=
               {k: v for k, v in new.items() if k != "candidates"}
            or active.get("status") != "HOLD" or active.get("missing") != ["platform_evidence"]
            or active.get("launch_verified") is not False or active.get("execution_authorized") is not False):
        return False
    changes = [(a, b) for a, b in zip(before, after) if a != b]
    return (len(changes) == 1
            and changes[0][0]["task_id"] == active["task_id"]
            and "review_admission" not in changes[0][0] and bool(changes[0][1].get("review_admission"))
            and changes[0][0] == {k: v for k, v in changes[0][1].items() if k != "review_admission"})


def project(ref, decision):
    require(delta.sha(ref) and delta.repo_path(decision) and re.fullmatch(
        r"\.handoff/checkpoints/[\w.-]+/decision\.json", decision), "fixed decision required")
    s, n = [delta.strict_json(blob(ref, p)) for p in PAIR]
    require(s["current_task"] == n["current_w07_personal"] and
            s["strategy_navigation"] == n["strategy_navigation"], "unreconciled input pair")
    pins = {}
    def read(name):
        require(re.fullmatch(r"[\w-]+\.(md|json)", name), "checkpoint files only")
        path = decision.rsplit("/", 1)[0] + "/" + name
        raw = blob(ref, path)
        pins[path] = digest(raw)
        return raw
    d = delta.strict_json(read("decision.json"))
    require(delta.sha(d["archive_base"]), "archive base")
    git("merge-base", "--is-ancestor", d["archive_base"], ref)
    current = read_receipt(ref, d["receipt"], d["task_id"])
    history = {}
    for key in d["history"]:
        require(key.startswith("latest_") and s[key] == n[key], "divergent index " + key)
        old = s[key]
        row = read_receipt(ref, old["receipt"], old["task_id"])
        require(all(row[k] == v for k, v in old.items() if k in row), "historical drift " + key)
        history[key] = {**old, **row}
        s[key] = n[key] = history[key]
    history["current_task"] = current
    require(d["evidence"], "original evidence required")
    for name in d["evidence"]:
        read(name)
    if follow := d.get("follow_up"):
        require(follow["source"] == d["work_head"], "diagnostic source mismatch")
        lines = delta.strict_json(read("actions-excerpts.json"))[str(follow["job"])]
        results = [delta.strict_json(line.split("_PRIMARY ", 1)[1]) for line in lines if "_PRIMARY " in line]
        require(len(results) == 1 and all(results[0][k] == follow[k] for k in ("phase", "status"))
                and any(line.endswith("_CLEANUP " + follow["cleanup"]) for line in lines),
                "follow-up evidence mismatch")
    missing = reviews(d["reviews"], read)
    if not missing:
        # Structure and binding are necessary, never proof of an isolated seat.
        roles = d["reviews"]
        proof = delta.strict_json(read(roles["platform_evidence"]))
        require(proof["task_id"] == current["task_id"] and
                proof["receipt_sha256"] == current["receipt_sha256"], "stale platform record")
        sessions = set()
        for name in ("self", "cold", "review"):
            event = proof[name]
            require(event["seat"] == roles[name]["seat"] and event["session"] and
                    event["session"] not in sessions and event["source_locator"] and
                    event["sha256"] == digest(read(roles[name]["file"])), "seat or output mismatch")
            sessions.add(event["session"])
            if name != "self":
                require(event["direct_originals"] is True and event["fresh_context"] is True,
                        "independent access unknown")
        require(proof["cold"]["saw_self_evaluation"] is False and
                proof["cold"]["draft_sha256"] == digest(read(roles["draft"]["file"])) and
                proof["review"]["final_sha256"] == digest(read(roles["final"]["file"])),
                "unbound draft, revision or cold context")
    prior_source = s.get("round_source", {})
    previous = prior_source.get("reviews", {})
    same_review_migration = (
        prior_source.get("decision") == decision and previous == d["reviews"]
        and s["current_task"] == current and prior_source.get("work_head") == d["work_head"]
        and admission_only_change(delta.strict_json(blob(prior_source["ref"], decision)),
                                  d, s["next_engineering"])
        and all(prior_source["sha256"].get(path) == value for path, value in pins.items()
                if path != decision)
    )
    past = {r["seat"].strip().casefold() for r in previous.values()
            if isinstance(r, dict) and r.get("seat")}
    for role in ("cold", "review"):
        if seat := d["reviews"].get(role):
            require(same_review_migration or seat["seat"].strip().casefold() not in past,
                    "seat rotation missing")
    # A reserved prompt-only directory is not an experiment result. Check
    # actual receipts for proposed IDs, including ones outside the short index.
    known = set()
    proposed = {item["task_id"] for item in d["candidates"]}
    for path in git("ls-tree", "-r", "--name-only", ref, "--", ".handoff/checkpoints").decode().splitlines():
        match = delta.RECEIPT.fullmatch(path)
        if match and match[1] in proposed:
            record = delta.receipt_record(path, ref, delta.strict_json(blob(ref, path)), match[1])
            require(record.get("task") == match[1] and record.get("status"), "unresolved proposed task")
            known.add(match[1])
    choice = choose(d["candidates"], history, known)
    task = dict(task_id=current["task_id"], goal="HOLD", owner_required=None,
                resume="Reassess documented blockers and current authority", dependencies=[])
    if choice:
        task.update({k: choice[k] for k in ("task_id", "goal", "owner_required", "resume",
                     "dependencies", "value", "cost", "validation", "blockers", "scope") if k in choice})
    final = d["reviews"].get("final")
    if final and choice:
        prompt = read(final["file"]).decode("utf8")
        require(task["task_id"] in prompt.splitlines()[0].split(), "prompt task mismatch")
        task["prompt"] = decision.rsplit("/", 1)[0] + "/" + final["file"]
    missing, admission = review_admission(missing, choice, d["reviews"], read)
    if admission:
        task.update(review_admission=admission,
                    platform_evidence_status=("PRESENT_NOT_AUTHENTICATED"
                                              if d["reviews"].get("platform_evidence") else "ABSENT"),
                    resume=("Verify actual separate reviewers, direct originals, exact scope, live refs "
                            "and existing authority. Platform isolation is informational for this task."))
    task.update(status="HOLD" if missing or not choice else "PREPARATION_PENDING_READBACK",
                missing=missing, launch_verified=False, execution_authorized=False,
                platform_independence="UNVERIFIED", archive_status="VERIFY_AT_CONSUMPTION")
    stamped = git("show", "-s", "--format=%cI", ref).decode().strip()
    source = dict(ref=ref, decision=decision, updated_at=stamped, sha256=pins,
                  work_branch=d["work_branch"], work_head=d["work_head"],
                  follow_up=d.get("follow_up"), reviews=d["reviews"])
    require(delta.sha(source["work_head"]), "missing work pin")
    if not os.environ.get("DF_ARCHIVE_MIRROR"):
        require(git("cat-file", "-t", source["work_head"]).strip() == b"commit", "work commit unavailable")
        for row in history.values():
            if row.get("candidate_branch") and row.get("candidate_commit"):
                branch = row["candidate_branch"]
                require(re.fullmatch(r"work/[a-zA-Z0-9_./-]+", branch), "branch missing")
                git("merge-base", "--is-ancestor", row["candidate_commit"], "refs/remotes/origin/" + branch)
    s["current_task"] = n["current_w07_personal"] = current
    s["global_state"]["as_of"] = stamped
    s["global_state"]["current_engineering"] = dict(
        receipt=current["receipt"], result=current["status"], next_task=task["task_id"],
        next_status=task["status"], formal_acceptance="UNCHANGED", source=ref)
    for doc in (s, n):
        doc["round_source"] = source
        doc["latest_next_engineering_preparation"] = doc["next_engineering"] = task
        nav = doc["archive_navigation"]
        nav["current_w07_personal_checkpoint"] = nav["latest_checkpoint"] = current["checkpoint"]
    n.update(task_id=task["task_id"], status=task["status"], recommended_next=task["goal"])
    n["continuation_disposition"].update(status=task["status"], source=current["receipt"],
                                        gate=task["resume"], next_engineering=task)
    return {p: (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode()
            for p, obj in zip(PAIR, (s, n))}


def check(head):
    state = delta.strict_json(blob(head, PAIR[0]))
    src = state["round_source"]
    ref = src["ref"]
    require(delta.sha(ref), "bad round source")
    git("merge-base", "--is-ancestor", ref, head)
    expected = project(ref, src["decision"])
    decision = delta.strict_json(blob(ref, src["decision"]))
    watched = {"current_task", "current_w07_personal", "next_engineering", "round_source",
               "latest_next_engineering_preparation", "task_id", "status", "recommended_next",
               "continuation_disposition", *decision["history"]}
    for path in PAIR:
        actual, wanted = delta.strict_json(blob(head, path)), delta.strict_json(expected[path])
        require(all(actual.get(k) == wanted.get(k) for k in watched), "stale pair " + path)
        for k in ("latest_checkpoint", "current_w07_personal_checkpoint"):
            require(actual["archive_navigation"][k] == wanted["archive_navigation"][k], "navigation drift")
        if path == PAIR[0]:
            require(actual["global_state"]["current_engineering"] ==
                    wanted["global_state"]["current_engineering"], "global_state drift")
    changed = git("diff", "--no-renames", "--name-only", ref, head, "--",
                  ".handoff/checkpoints").decode().splitlines()
    protected = {".handoff/" + state[key]["checkpoint"] for key in decision["history"] + ["current_task"]}
    require(not any(delta.RECEIPT.fullmatch(p) or p in src["sha256"] or p in protected
                    for p in changed), "new or altered evidence: reconcile before publication")
    return state["next_engineering"]


def sync(ref, decision):
    expected = project(ref, decision)
    require(not os.environ.get("DF_ARCHIVE_MIRROR"), "read-only mirror")
    require(git("rev-parse", "HEAD").decode().strip() == ref, "head moved")
    before = {p: (ROOT / p).read_bytes() for p in PAIR}
    if before == expected:
        return "NO_CHANGE"
    require(all(before[p] == blob(ref, p) and not (ROOT / p).is_symlink() for p in PAIR)
            and not git("diff", "--cached", "--name-only"), "dirty pair or index")
    for p in PAIR:
        target = ROOT / p
        require(target.read_bytes() == before[p], "concurrent edit; inspect both files")
        stage = target.with_suffix(".json.pending")
        with stage.open("xb") as out:
            out.write(expected[p])
        require(target.read_bytes() == before[p], "concurrent edit; inspect pending file")
        stage.replace(target)
    require(all((ROOT / p).read_bytes() == expected[p] for p in PAIR), "inspect incomplete write")
    return "LOCAL_PAIR_ONLY_COMMIT_TOGETHER"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=("sync", "check", "brief", "resume"))
    ap.add_argument("ref")
    ap.add_argument("path", nargs="?")
    args = ap.parse_args()
    ref = args.ref
    require(delta.sha(ref), "full commit required")
    if args.mode == "sync":
        print(sync(ref, args.path))
    elif args.mode == "brief":
        m = delta.RECEIPT.fullmatch(args.path)
        require(m, "receipt path")
        fact = read_receipt(ref, args.path, m[1])
        print("本轮新冷评席，先独立回读原始日志与候选源码，再读回执。"
              "拒绝复用执行上下文，记录直接读取凭据及局限。按 A 评价并按 C 起草，交另一新席改稿。")
        # Supply raw locators first, without projecting the executor verdict.
        locators = {k: v for k, v in fact.items() if k not in ("status", "phase")}
        print(ref, json.dumps(locators, ensure_ascii=False))
        print(blob(ref, TEMPLATE).decode())
    else:
        task = check(ref)
        if args.mode == "resume":
            import aem002
            import aem002_refresh as refresh
            import strategy
            from urllib.parse import quote
            transport = aem002.git_transport(ROOT)
            def read(rev, path):
                return transport(strategy.RAW + rev + "/" + quote(path, safe="/"))
            def compare(base, head):
                git("merge-base", "--is-ancestor", base, head)
                return True, git("diff", "--no-renames", "--name-only", base, head).decode().splitlines()
            fresh = refresh.freshness(lambda: strategy.remote_head(transport), read, compare)
            require(fresh["observed_head"] == ref and fresh["status"] == "COVERED_EXCEPT_VERIFIED_PUBLICATION",
                    "remote archive or AEM coverage pending")
            src = delta.strict_json(blob(ref, PAIR[0]))["round_source"]
            require(re.fullmatch(r"work/[\w./-]+", src["work_branch"]), "work branch")
            actual = git("ls-remote", "--exit-code", "origin", "refs/heads/" + src["work_branch"])
            require(actual.split()[0].decode() == src["work_head"], "work moved; retire old proposal")
            require(task["status"] == "PREPARATION_PENDING_READBACK", "missing review or dependencies")
            require(strategy.remote_head(transport) == ref, "archive moved")
            print("C §13: verify actual separate seats, direct originals, authority, prerequisites and no in-flight work.")
            if task.get("review_admission") == "ordinary_synthetic_development":
                print("Bounded synthetic development only. No platform independence claim or real protected authority.")
            print(blob(ref, task["prompt"]).decode())
        else:
            print(json.dumps(task, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit("HOLD " + str(exc))
