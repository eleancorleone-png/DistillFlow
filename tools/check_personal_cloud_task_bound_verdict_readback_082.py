"""082 installed raw 078 verdict readback; synthetic public fixtures only."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

H = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_task_bound_integer_verdict_078.py")))
invoke, digest, wire, policy, snapshot = (H[k] for k in ("invoke", "digest", "wire", "policy", "snapshot"))
PASS = "INSTALLED_TASK_BOUND_VERDICT_READBACK_PASS_082"
READBACK = "task-bound-verdict-readback"


def need(ok, label):
    if not ok:
        raise RuntimeError("READBACK_082_" + label)


def verify(installed, scratch):
    if os.name != "nt":
        need(sys.platform.startswith("linux") and os.geteuid() != 0, "LINUX_NONROOT_REQUIRED")
    area = scratch / "task-bound-verdict-readback-082"
    area.mkdir(mode=0o700)
    source, away, saved, caller = (area / n for n in ("source", "away", "saved", "caller"))
    for d in (source, away, saved, caller):
        d.mkdir(mode=0o700)
    launch = installed / "preview" / "launch.py"

    def stage(folder, name, raw):
        path = folder / name
        path.write_bytes(raw)
        return path

    def direct(code, *argv):
        result = invoke(launch, caller, *argv)
        need(result.returncode == code and not result.stderr and result.stdout.endswith(b"\n")
             and len(result.stdout.splitlines()) == 1, "RAW_EXIT_" + str(argv[0]))
        return result.stdout

    def jp(raw):
        return json.loads(raw.decode("utf-8"))

    def canonical(doc):
        return wire(doc) + b"\n"

    baseline = stage(source, "baseline.txt", b"def clearance(n):\r\n    return n + 11\r\n")
    proposal = stage(source, "proposal.json", wire(dict(before="n + 11", after="n - 4")))
    cases = []
    for i, expected in enumerate((-6, -7)):
        task = stage(source, f"task-{i}.txt",
                     b"Goal: Compare public synthetic clearance totals.\r\n" +
                     [b"Requirement: Keep original case order.\r\n", b"Requirement: Flag departures.\r\n"][i])
        rule = stage(source, f"policy-{i}.json", wire(policy("clearance", ["n"], ((5,), 1), ((-2,), expected))))
        files = (task, baseline, proposal, rule)
        roles = dict(zip(H["ROLES"], files[1:]))
        pinargs = ["--task-file", task, "--task-sha256", digest(task.read_bytes()),
                   *[a for r, p in roles.items() for a in ("--" + r + "-sha256", digest(p.read_bytes()))]]
        pathargs = [a for r, p in roles.items() for a in ("--" + r, p)]
        preview = direct(0, H["VERB"], "--binding-preview", *pinargs)
        old_code = 0 if i == 0 else 3
        raw = direct(old_code, H["VERB"], "--bound-evaluate", *pinargs,
                     "--expected-binding-sha256", jp(preview)["binding_sha256"], *pathargs)
        unbound = direct(old_code, H["VERB"], *[a for r, p in roles.items()
                                               for a in ("--" + r, p, "--" + r + "-sha256",
                                                         digest(p.read_bytes()))])
        doc = jp(raw)
        projection = dict(doc)
        need(projection.pop("binding") == jp(preview)["binding"]
             and projection.pop("binding_sha256") == jp(preview)["binding_sha256"]
             and canonical(projection) == unbound, "EXISTING_CLI_PROJECTION")
        need(doc["status"] == ("CANDIDATE_MATCHED" if i == 0 else "CANDIDATE_MISMATCH")
             and [r["expected"] for r in doc["cases"]] == [1, expected]
             and [r["candidate"]["actual"] for r in doc["cases"]] == [1, -6]
             and all(doc[k] is False for k in H["FLAGS"]) and canonical(doc) == raw,
             "REAL_ORDERED_078")
        # The independent pin is retained in the witness before writing the payload.
        received_pin = digest(raw)
        kept = stage(saved, f"verdict-{i}.json", raw)
        cases.append((files, kept, received_pin, raw, preview, unbound, old_code))

    need(cases[0][2] != cases[1][2], "DISTINCT_VERDICTS")
    original = tuple(sorted(source.iterdir()))
    for p in original:
        p.rename(away / p.name)
    need(not list(source.iterdir()) and all(not p.exists() for p in original), "INPUTS_ABSENT")

    for files, kept, pin, raw, preview, unbound, old_code in cases:
        argv = (READBACK, "--file", kept, "--expected-sha256", pin)
        need(direct(old_code, *argv) == raw, "FRESH_EXACT_RAW")
        # Separate observation: normal processes above contain no instrumentation.
        # Observe the same stable path/read hooks, opens, and evaluator used by 078.
        # A verdict-file positive control proves the observation was not inert.
        tracked = [[str(p), label] for p, label in zip(files, ("task", *H["ROLES"]))]
        tracked += [[str(away / p.name), "moved-" + label] for p, label in
                    zip(files, ("task", *H["ROLES"]))]
        tracked.append([str(kept), "retained"])
        run = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", H["ENTRY_TRACE"],
                              H["TRACER"], json.dumps(tracked), "", str(launch), *map(str, argv)],
                             cwd=caller, env={"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {},
                             stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        need(run.returncode == old_code and run.stdout == raw, "TRACE_RAW")
        prefix = H["TRACE_PREFIX"].encode()
        lines = run.stderr.splitlines()
        need(len(lines) == 1 and lines[0].startswith(prefix), "TRACE_MARKER")
        trace = jp(lines[0][len(prefix):])
        need(trace["paths"] == ["retained"] and trace["reads"] == ["retained"]
             and trace["opens"] == ["retained"] and trace["evaluation"] == 0
             and trace["drift_injected"] is False, "TRACE_SCOPE")

    _, kept, pin, raw, preview, unbound, _ = cases[0]
    malformed = jp(raw)
    malformed["cases"][0]["number"] = True
    changed = jp(raw)
    replacement = "1" * 64
    changed["binding"]["task_source_sha256"] = replacement
    changed["binding_sha256"] = digest(wire(changed["binding"]))
    stage(caller, "relative.json", raw)
    negatives = {
        "unbound": unbound, "preview": preview,
        "clarification": canonical(dict(H["FLAGS"], status="CLARIFY", clarification_ranges=[])),
        "hold": canonical(H["HOLD"]),
        "duplicate": raw.replace(b'"dispatch":false', b'"dispatch":false,"dispatch":false', 1),
        "noncanonical": b" " + raw,
        "truncated": raw[:-2],
        "missing_lf": raw[:-1],
        "crlf": raw[:-1] + b"\r\n",
        "oversize": b" " * (1024 * 1024),
        "invalid_utf8": b"\xff" + raw,
        "repin_type": canonical(malformed),
        "repin_binding": canonical(dict(jp(raw), binding_sha256="0" * 64)),
        "repin_flag": canonical(dict(jp(raw), dispatch=True)),
    }
    need(negatives["duplicate"] != raw, "DUPLICATE_INSERTED")
    staged = {name: stage(saved, name + ".json", body) for name, body in negatives.items()}
    wrong = stage(saved, "self-consistently-changed.json", canonical(changed))
    before = snapshot(area)

    def refuse(label, path, *extra):
        run = invoke(launch, caller, READBACK, "--file", path, *extra)
        need(run.returncode == 2 and raw not in run.stdout and raw not in run.stderr, label)
        if run.stdout:
            hold = jp(run.stdout)
            need(hold.get("status") == "HOLD" and "cases" not in hold and "binding" not in hold, label + "_LEAK")

    for name, path in staged.items():
        refuse(name, path, "--expected-sha256", digest(negatives[name]))
    refuse("wrong_pin", kept, "--expected-sha256", "0" * 64)
    refuse("missing_pin", kept)
    refuse("empty_pin", kept, "--expected-sha256", "")
    refuse("changed_under_original_pin", wrong, "--expected-sha256", pin)
    refuse("directory", saved, "--expected-sha256", pin)
    refuse("relative_file", "relative.json", "--expected-sha256", pin)
    need(snapshot(area) == before, "OBSERVED_FILES_UNCHANGED")
    print(json.dumps(dict(status=PASS, platform="windows" if os.name == "nt" else "linux",
                          fresh_normal_reads=2, exact_wire_with_lf=True,
                          separately_instrumented_reads=2, tracked_source_reads=0,
                          tracked_evaluator_calls=0, observed_files_unchanged=True,
                          refusal_count=len(negatives) + 6, verdict_sha256=[x[2] for x in cases],
                          external_pin_attests_production=False, input_identity_verified=False,
                          task_intent_verified=False, coverage_verified=False,
                          os_wide_telemetry=False, **H["FLAGS"]), sort_keys=True))


if __name__ == "__main__":
    verify(*map(lambda x: Path(x).resolve(), sys.argv[1:]))
