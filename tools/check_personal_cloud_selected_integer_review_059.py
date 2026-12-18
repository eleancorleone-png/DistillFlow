"""Run the installed 059 integer data comparison against independent fixed oracles."""
import json
import os
from pathlib import Path
import runpy
import sys

H = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_task_intent_review_057.py")))
invoke, digest = H["invoke"], H["digest"]
BASE = "549ef1cf8a92bb7ed810afd58de06520bbff0a71"
PIN = "51bfc7b69cba9b0bbb378557eb19a639d753cd7389df09081d0ed0e23b731112"
PROFILE = "distillflow/pure-integer-data/1"
PROFILE_PIN = "514d5942c76329fa63c5dbdb140beb34f08e6a2c28e13aef183ae4b0f28c7b60"
PASS = "INSTALLED_SELECTED_INTEGER_DATA_REVIEW_PASS_059"
FLAGS = dict(execution_eligible=False, dispatch=False, release=False, formal_acceptance=False)


def need(value, category):
    if not value:
        raise RuntimeError("INTEGER_059_" + category)


def row(run, code, category):
    need(run.returncode == code and not run.stderr and len(run.stdout.splitlines()) == 1,
         category + "_EXIT")
    return json.loads(run.stdout)


def wire(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def verify(installed, scratch, archive, installer):
    area = scratch / "integer-059"
    area.mkdir(mode=0o700)
    cwd, inputs, old_home = (area / x for x in ("caller", "input", "old"))
    for path in (cwd, inputs, old_home):
        path.mkdir(mode=0o700)
    need(digest(archive.read_bytes()) == PIN, "OLD_PIN")
    need(row(invoke(installer, cwd, "init-workspace", old_home, installer_profile=True),
             0, "OLD_INIT") == {"status": "WORKSPACE_READY"}, "OLD_INIT")
    receipt = row(invoke(installer, cwd, "install", archive, "--sha256", PIN, "--workspace",
                         old_home, installer_profile=True), 0, "OLD_INSTALL")
    label = "distillflow-personal-cloud@0.50.0"
    need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED" and
         receipt["workspace_relative_path"] == label and receipt["sha256"] == PIN, "OLD_RECEIPT")
    old = old_home / label
    need(json.loads((old / "SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"] == BASE,
         "OLD_PROVENANCE")
    old_launch = old / "preview" / "launch.py"
    need(row(invoke(old_launch, cwd, "doctor"), 0, "OLD_DOCTOR") ==
         {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
         "OLD_DOCTOR")
    launch = installed / "preview" / "launch.py"
    written = {}

    def save(name, data):
        path = inputs / name
        path.write_bytes(data)
        written[path] = data
        return path

    def arguments(left, right, policy):
        return [opt for name, path in zip(("baseline", "candidate", "policy"), (left, right, policy))
                for opt in ("--" + name, path, "--" + name + "-sha256", digest(written[path]))]

    def run(args, launcher=launch):
        return invoke(launcher, cwd, "integer-data-review", *args)

    def reject(args, tag):
        need(row(run(args), 2, tag) ==
             dict(FLAGS, status="HOLD", reason="INTEGER_DATA_REVIEW_UNAVAILABLE"), tag + "_REDACTED")

    def policy_for(target, signature, *pairs):
        return dict(schema="DF-INTEGER-REVIEW/1", target=target, signature=signature,
                    cases=[dict(inputs=list(inputs), expected=expect) for inputs, expect in pairs])

    def observation(actual, expected):
        return dict(actual=actual, status="matched" if actual == expected else "mismatch")

    # The expected actual integers were derived manually from the simple
    # expressions, not via an import or execution of the selected texts.
    pa = policy_for("measure", ["x", "y"], ((-2, 3), 0), ((5, 2), 3), ((-1, -4), -3))
    pb = policy_for("ticks", ["n"], ((3,), 6), ((-3,), -5))
    known = (
        (b"def measure(x, y):\n    return (x - y) // 2\n",
         b"def measure(x, y):\n    return (x + y) // 2\n", pa, [-3, 1, 1], [0, 3, -3], 0),
        (b"def ticks(n):\r\n    return n + 2\r\n",
         b"def ticks(n):\n    return n * 2\n", pb, [5, -1], [6, -6], 3))
    normalized = []
    for i, (before, after, policy, actual_l, actual_r, code) in enumerate(known):
        l = save(f"left-{i}.txt", before)
        r = save(f"right-{i}.txt", after)
        p = save(f"cases-{i}.json", wire(policy) + b"\n")
        opts = arguments(l, r, p)
        if i == 0:
            historical = run(opts, old_launch)
            need(historical.returncode == 2 and not historical.stdout and b"invalid choice" in historical.stderr,
                 "OLD_VERB_ABSENT")
        rows = [dict(number=n, expected=case["expected"], baseline=observation(al, case["expected"]),
                     candidate=observation(ar, case["expected"]))
                for n, (case, al, ar) in enumerate(zip(policy["cases"], actual_l, actual_r), 1)]
        def arm(name, source):
            matched = sum(item[name]["status"] == "matched" for item in rows)
            return dict(source_sha256=digest(source), totals=dict(matched=matched, mismatch=len(rows)-matched))
        expected = dict(FLAGS, status="CANDIDATE_MATCHED" if code == 0 else "CANDIDATE_MISMATCH",
                        schema="DF-INTEGER-REVIEW-RESULT/1", profile=PROFILE, profile_sha256=PROFILE_PIN,
                        policy_sha256=digest(written[p]), baseline=arm("baseline", before),
                        candidate=arm("candidate", after), cases=rows)
        got = row(run(opts), code, "MATCH_ORACLE" if code == 0 else "MISMATCH_ORACLE")
        need(got == expected, "ACTUAL_CASE_ROWS")
        normalized.append(digest(wire(got)))

    l, r, p = [inputs / name for name in ("left-0.txt", "right-0.txt", "cases-0.json")]
    opts = arguments(l, r, p)
    rejected = []
    def bad(args, tag):
        reject(args, tag)
        rejected.append(tag)

    bad(opts[:3]+["0"*64]+opts[4:], "WRONG_PIN")
    bad(opts+opts[2:4], "DUPLICATE_PIN")
    bad([opts[0], r, *opts[2:5], l, *opts[6:]], "SWAP_UNCHANGED_PINS")
    bad(opts[:-2], "MISSING_PIN")
    bad(["--baseline", l.name, *opts[2:]], "RELATIVE_PATH")
    link = inputs / "linked.txt"
    os.link(l, link)
    bad(["--baseline", link, *opts[2:]], "HARDLINK")
    link.unlink()
    if os.name != "nt":
        link.symlink_to(l)
        bad(["--baseline", link, *opts[2:]], "SYMLINK")
        link.unlink()
    cases_n = lambda cases: dict(pa, cases=cases)
    invalid_policies = {
        "BAD_SCHEMA": wire(dict(pa, schema="DF-INTEGER-REVIEW/2")),
        "UNKNOWN_FIELD": wire(dict(pa, notes="inert")),
        "DUPLICATE_FIELD": wire(pa)[:-1] + b',"target":"measure"}',
        "WRONG_TARGET": wire(dict(pa, target="other")),
        "WRONG_SIGNATURE": wire(dict(pa, signature=["y", "x"])),
        "ZERO_ARITY": wire(dict(pa, signature=[])),
        "BOOL_INPUT": wire(cases_n([dict(inputs=[True, 1], expected=0)])),
        "BOOL_EXPECTED": wire(cases_n([dict(inputs=[2, 1], expected=True)])),
        "FLOAT": wire(cases_n([dict(inputs=[2, 1], expected=1.0)])),
        "RANGE": wire(cases_n([dict(inputs=[2**64, 1], expected=0)])),
        "DUPLICATE_INPUT": wire(cases_n([pa["cases"][0]] * 2)),
        "TOO_MANY": wire(cases_n([dict(inputs=[n, 1], expected=0) for n in range(17)])),
        "EMPTY_CASES": wire(cases_n([])),
        "POLICY_SIZE": b" " * 4097,
        "BAD_UTF8": b"\xff"
    }
    for tag, data in invalid_policies.items():
        bad(arguments(l, r, save(tag+".json", data)), tag)
    invalid_sources = {
        "CALL": b"def measure(x, y):\n    return x(y)\n",
        "ATTRIBUTE": b"def measure(x, y):\n    return x.real\n",
        "POWER": b"def measure(x, y):\n    return x ** y\n",
        "COMMENT": b"def measure(x, y):\n    return x + y  # unsupported\n",
        # Division by zero occurs only on the second listed case: no first row may escape.
        "DIVISION_ZERO_AFTER_FIRST": b"def measure(x, y):\n    return x // (y - 2)\n",
        "INTERMEDIATE_RANGE": b"def measure(x, y):\n    return x * 18446744073709551615 - x\n",
        "DEPTH": b"def measure(x, y):\n    return " + b"-"*30 + b"x\n",
        "SOURCE_SIZE": b" "*1025,
    }
    for tag, data in invalid_sources.items():
        bad(arguments(l, save(tag+".txt", data), p), tag)
    managed = inputs / "managed"
    managed.mkdir()
    (managed / ".distillflow").mkdir()
    marked = managed / "ordinary.txt"
    marked.write_bytes(written[l])
    written[marked] = written[l]
    bad(arguments(marked, r, p), "MANAGED_PROJECT")
    need(not list(cwd.iterdir()) and set(area.iterdir()) == {cwd, inputs, old_home}
         and all(path.read_bytes() == content for path, content in written.items())
         and digest(archive.read_bytes()) == PIN, "FILES_UNCHANGED")
    print(json.dumps(dict(status=PASS, baseline=BASE, old_verb_absent=True,
                          real_pairs=2, matched_candidate=1, actual_candidate_mismatch=1,
                          negative_floor_checked=True, case_count=5, holds=len(rejected),
                          rejected_cases=rejected, ordered_review_sha256=normalized,
                          observed_inputs_unchanged=True, os_wide_telemetry=False, **FLAGS), sort_keys=True))


if __name__ == "__main__":
    verify(*map(lambda arg: Path(arg).resolve(), sys.argv[1:]))
