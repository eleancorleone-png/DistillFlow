"""Verify real installed 061 with public synthetic arithmetic text only."""
import json
import os
from pathlib import Path
import runpy
import sys

H = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_task_intent_review_057.py")))
invoke, digest = H["invoke"], H["digest"]
BASE = "a095c282859f7f1ce31e2349a876475c3b9ab5bc"
PIN = "6c2727598ed19c08b7d2c8c4e72776995eb40a2581a5a132dcb1589f6d12d96f"
PROFILE = "distillflow/pure-integer-data/1"
PROFILE_PIN = "514d5942c76329fa63c5dbdb140beb34f08e6a2c28e13aef183ae4b0f28c7b60"
PASS = "INSTALLED_INTEGER_PROPOSAL_REVIEW_PASS_061"
FLAGS = dict(execution_eligible=False, dispatch=False, release=False, formal_acceptance=False)
HOLD = dict(FLAGS, status="HOLD", reason="INTEGER_DATA_REVIEW_UNAVAILABLE")


def need(condition, category):
    if not condition:
        raise RuntimeError("PROPOSAL_061_" + category)


def row(result, code, category):
    need(result.returncode == code and not result.stderr and len(result.stdout.splitlines()) == 1,
         category + "_EXIT")
    return json.loads(result.stdout)


def wire(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def policy(target, signature, *cases):
    return dict(schema="DF-INTEGER-REVIEW/1", target=target, signature=signature,
                cases=[dict(inputs=list(inputs), expected=expected) for inputs, expected in cases])


def observation(actual, expected):
    return dict(actual=actual, status="matched" if actual == expected else "mismatch")


def snapshot(root):
    return {p.relative_to(root).as_posix(): (p.read_bytes() if p.is_file() else None)
            for p in root.rglob("*")}


def verify(installed, scratch, archive, installer):
    area = scratch / "proposal-061"
    area.mkdir(mode=0o700)
    cwd, inputs, material, old_home = (area / n for n in ("caller", "input", "oracle", "old"))
    for path in (cwd, inputs, material, old_home):
        path.mkdir(mode=0o700)
    need(digest(archive.read_bytes()) == PIN, "OLD_PIN")
    need(row(invoke(installer, cwd, "init-workspace", old_home, installer_profile=True),
             0, "OLD_INIT") == {"status": "WORKSPACE_READY"}, "OLD_INIT")
    receipt = row(invoke(installer, cwd, "install", archive, "--sha256", PIN, "--workspace",
                         old_home, installer_profile=True), 0, "OLD_INSTALL")
    label = "distillflow-personal-cloud@0.52.0"
    need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED"
         and receipt["workspace_relative_path"] == label and receipt["sha256"] == PIN, "OLD_RECEIPT")
    old = old_home / label
    need(json.loads((old / "SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"] == BASE,
         "OLD_PROVENANCE")
    old_launch = old / "preview" / "launch.py"
    launch = installed / "preview" / "launch.py"
    for l in (old_launch, launch):
        need(row(invoke(l, cwd, "doctor"), 0, "DOCTOR") ==
             {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
             "DOCTOR")

    def save(name, data, directory=inputs):
        p = directory / name
        p.write_bytes(data)
        return p

    def opts(*pairs):
        return [item for role, path in pairs
                for item in ("--" + role, path, "--" + role + "-sha256", digest(path.read_bytes()))]

    def run(args, launcher=launch, work=cwd):
        return invoke(launcher, work, "integer-data-review", *args)

    cases_a = policy("clearance", ["n"], ((5,), 1), ((-2,), -6))
    cases_b = policy("badges", ["x", "y"], ((-2, 4), 0), ((7, 3), 4))
    # Expected values are independent integer arithmetic, not a product invocation.
    fixtures = (
        (b"def clearance(n):\r\n    return n + 11\r\n",
         b"n + 11", b"n - 4", cases_a, (16, 9), (1, -6), 0),
        (b"def badges(x, y):\n    return (x - y) // 3\n",
         b"x - y", b"x + y", cases_b, (-2, 1), (0, 3), 3),
    )
    fingerprints = []
    for idx, (raw, before, after, rules, actual_left, actual_right, exit_code) in enumerate(fixtures):
        base = save(f"source-{idx}.py", raw)
        edit = save(f"change-{idx}.json", wire(dict(before=before.decode(), after=after.decode())))
        cases = save(f"cases-{idx}.json", wire(rules))
        args = opts(("baseline", base), ("proposal", edit), ("policy", cases))
        need(row(run(args, old_launch), 2, "OLD_MODE") == HOLD, "OLD_MODE")
        before_state = snapshot(inputs)
        need(not list(material.iterdir()) if idx == 0 else len(list(material.iterdir())) == 1,
             "NO_CANDIDATE_YET")
        got = row(run(args[4:] + args[:4]), exit_code, "PROPOSAL")
        need(snapshot(inputs) == before_state and not list(cwd.iterdir()), "PRODUCT_WRITES")
        offset = raw.index(before)
        candidate = raw[:offset] + after + raw[offset+len(before):]
        rows = [dict(number=i, expected=c["expected"], baseline=observation(l, c["expected"]),
                     candidate=observation(r, c["expected"]))
                for i, (c, l, r) in enumerate(zip(rules["cases"], actual_left, actual_right), 1)]
        def arm(name, source):
            matched = sum(x[name]["status"] == "matched" for x in rows)
            return dict(source_sha256=digest(source), totals=dict(matched=matched, mismatch=len(rows)-matched))
        expected = dict(FLAGS, status="CANDIDATE_MATCHED" if exit_code == 0 else "CANDIDATE_MISMATCH",
                        schema="DF-INTEGER-REVIEW-RESULT/1", profile=PROFILE, profile_sha256=PROFILE_PIN,
                        policy_sha256=digest(cases.read_bytes()), baseline=arm("baseline", raw),
                        candidate=arm("candidate", candidate), cases=rows)
        projection = dict(expected, schema="DF-INTEGER-PROPOSAL-REVIEW-RESULT/1",
                          proposal=dict(source_sha256=digest(edit.read_bytes()),
                                        baseline_range=[offset, offset+len(before)],
                                        candidate_range=[offset, offset+len(after)]))
        need(got == projection, "EXACT_BOUND_CASES")
        if idx == 1:
            static = row(invoke(old_launch, cwd, "proposal-scope-review",
                                *opts(("source", base), ("proposal", edit)),
                                "--target", base.name, "--symbol", rules["target"]), 0, "OLD_STATIC")
            need(static["status"] == "STATIC_SCOPE_MATCH" and static["execution"] == "NOT_RUN"
                 and static["proposed_sha256"] == digest(candidate)
                 and not any(k in static for k in ("cases", "candidate", "policy_sha256")),
                 "OLD_STATIC_NOT_EVALUATION")
        # Created only after the new command exits; out of its working and input directories.
        artifact = save(f"materialized-{idx}.txt", candidate, material)
        historical = row(run(opts(("baseline", base), ("candidate", artifact), ("policy", cases)),
                             old_launch, material), exit_code, "OLD_CANDIDATE")
        need(historical == expected and artifact.read_bytes() == candidate, "OLD_EXACT_MATERIALIZED")
        fingerprints.append(digest(wire(got)))

    base, edit, cases = (inputs / n for n in ("source-0.py", "change-0.json", "cases-0.json"))
    args = opts(("baseline", base), ("proposal", edit), ("policy", cases))
    failures = []

    def bad(args, tag):
        need(row(run(args), 2, tag) == HOLD, tag + "_REDACTED")
        failures.append(tag)

    other = inputs / "source-1.py"
    bad(args + opts(("candidate", other)), "BOTH_MODES")
    bad(args + args[4:8], "DUPLICATE_PROPOSAL")
    bad(args[:3] + ["0"*64] + args[4:], "STALE_BASELINE_PIN")
    bad(args[:7] + ["0"*64] + args[8:], "STALE_PROPOSAL_PIN")
    bad(args[:-1] + ["0"*64], "STALE_POLICY_PIN")
    bad(["--baseline", base.name, *args[2:]], "RELATIVE")
    bad(opts(("baseline", base), ("proposal", base), ("policy", cases)), "SAME_FILE")
    link = inputs / "link.txt"
    os.link(edit, link)
    bad(opts(("baseline", base), ("proposal", link), ("policy", cases)), "HARDLINK")
    link.unlink()
    if os.name == "nt":
        alias = edit.with_name(edit.name.upper())
        bad(opts(("baseline", edit), ("proposal", alias), ("policy", cases)), "CASE_ALIAS")
    else:
        link.symlink_to(edit)
        bad(opts(("baseline", base), ("proposal", link), ("policy", cases)), "SYMLINK")
        link.unlink()
    blocked = inputs / "blocked"
    blocked.mkdir()
    (blocked / ".handoff").mkdir()
    bad(opts(("baseline", base), ("proposal", save("managed.json", edit.read_bytes(), blocked)),
             ("policy", cases)), "MANAGED")
    for tag, old_data, change_data, predicate in (
        ("HEADER", None, wire(dict(before="clearance", after="variance")), None),
        ("CROSS_BOUNDARY", None, wire(dict(before="return n + 11", after="return n - 4")), None),
        ("OVERLAP", b"def clearance(n):\n    return n + 111\n",
         wire(dict(before="11", after="7")), None),
        ("BARE_CR", b"def clearance(n):\r    return n + 11\r", None, None),
        ("MIXED_EOL", b"def clearance(n):\r\n    return n + 11\n", None, None),
        ("SOURCE_LIMIT", b" "*1025, None, None),
        ("PROPOSAL_LIMIT", None, b" "*4097, None),
        ("BLANK", None, wire(dict(before=" ", after="x")), None),
        ("EMPTY", None, wire(dict(before="", after="x")), None),
        ("EQUAL", None, wire(dict(before="11", after="11")), None),
        ("DUPLICATE_KEY", None, b'{"before":"11","before":"11","after":"7"}', None),
        ("EXTRA_FIELD", None, wire(dict(before="11", after="7", permission=True)), None),
        ("AFTER_NEWLINE", None, wire(dict(before="11", after="7\n")), None),
        ("AFTER_NON_ASCII", None, wire(dict(before="11", after="七")), None),
        ("ABSENT_LITERAL", None, wire(dict(before="76", after="7")), None),
        ("UNSUPPORTED_CALL", None, wire(dict(before="11", after="abs(n)")), None),
        ("UNSUPPORTED_POWER", None, wire(dict(before="n + 11", after="n ** 2")), None),
        ("LATE_DIVISION_ZERO", None, wire(dict(before="n + 11", after="20 // n")),
         wire(policy("clearance", ["n"], ((5,), 4), ((0,), 0)))),
    ):
        source_file = save("bad-source-"+tag+".txt", old_data) if old_data is not None else base
        edit_file = save("bad-edit-"+tag+".json", change_data) if change_data is not None else edit
        case_file = save("bad-case-"+tag+".json", predicate) if predicate is not None else cases
        before_state = snapshot(inputs)
        bad(opts(("baseline", source_file), ("proposal", edit_file), ("policy", case_file)), tag)
        need(snapshot(inputs) == before_state and not list(cwd.iterdir()), "REFUSAL_WRITES")

    print(json.dumps(dict(FLAGS, status=PASS, baseline=BASE, real_proposals=2, ordered_cases=4,
                          actual_proposal_mismatch=1, old_scope_match_not_run=True,
                          old_separate_candidate_verified=True, ordered_review_sha256=fingerprints,
                          held=len(failures), refusal_classes=failures, original_crlf_offsets=True,
                          observed_inputs_and_caller_unchanged=True, os_wide_telemetry=False), sort_keys=True))


if __name__ == "__main__":
    verify(*map(lambda arg: Path(arg).resolve(), sys.argv[1:]))
