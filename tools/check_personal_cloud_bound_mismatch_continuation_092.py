"""092 native dual-install delivery witness; public synthetic arithmetic only."""
import base64
import ctypes
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

H = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_task_bound_integer_verdict_078.py")))
invoke, digest, wire, policy, snapshot = (H[k] for k in ("invoke", "digest", "wire", "policy", "snapshot"))
ROLES, FLAGS = H["ROLES"], H["FLAGS"]
HOLD = dict(FLAGS, status="HOLD", reason="TASK_INTENT_UNAVAILABLE")
PASS = "INSTALLED_BOUND_MISMATCH_CONTINUATION_092_PASS"
PREPARE = "task-intent-prepare"


def need(condition, label):
    if not condition:
        raise RuntimeError("CONTINUATION_092_" + label)


def main(new, old, scratch):
    need(new != old and new not in old.parents and old not in new.parents, "DISTINCT_INSTALLS")
    need(all(scratch != p and p not in scratch.parents for p in (new, old)), "SCRATCH_OUTSIDE_INSTALLS")
    if os.name == "nt":
        need(ctypes.windll.shell32.IsUserAnAdmin() == 0, "ORDINARY_WINDOWS")
        platform = "windows"
    else:
        need(sys.platform == "linux" and os.geteuid() != 0, "NONROOT_LINUX")
        platform = "linux"
    launch, prior = (p / "preview" / "launch.py" for p in (new, old))
    need(all(p.is_file() for p in (launch, prior)), "INSTALLED_LAUNCHERS")
    installs = [snapshot(p) for p in (new, old)]
    with tempfile.TemporaryDirectory(prefix="df092-", dir=scratch) as tmp:
        root = Path(tmp).resolve()
        caller, selected, roles, moved = (root / name for name in ("caller", "selected", "roles", "moved"))
        for d in (caller, selected, roles, moved):
            d.mkdir(mode=0o700)

        def put(name, data, folder=selected):
            p = folder / name
            p.write_bytes(data)
            return p

        def pin(path):
            return digest(path.read_bytes())

        def run(*args, installed=launch):
            return invoke(installed, caller, *args)

        def out(code, label, *args, installed=launch):
            got = run(*args, installed=installed)
            need(got.returncode == code and not got.stderr and got.stdout.endswith(b"\n")
                 and len(got.stdout.splitlines()) == 1,
                 label + "_OUT_BYTES_" + str(len(got.stdout)) + "_EXIT_" + str(got.returncode) + "_" + repr(got.stderr[:256]))
            return json.loads(got.stdout), got.stdout

        for installed in (launch, prior):
            doctor, _ = out(0, "DOCTOR", "doctor", installed=installed)
            need(doctor == {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
                 "DOCTOR_SCOPE")

        same_goal = b"Goal: Compare public synthetic clearance totals.\r\n"
        a = put("task.txt", same_goal + b"Requirement: Keep original case order.\r\n")
        b = put("different-task.txt", same_goal + b"Requirement: Flag departures first.\r\n")
        clarify = put("clarify.txt", same_goal + b"Ambiguity: Which totals should be shown?\r\n")
        baseline = put("arithmetic-source.txt", b"def clearance(n):\r\n    return n + 11\r\n", roles)
        proposal = put("arithmetic-change.json", wire(dict(before="n + 11", after="n - 4")), roles)

        def taskargs(task):
            return ["--file", task, "--sha256", pin(task)]

        def opts(task, verdict, vp=None, *, opaque=False):
            name = "reference" if opaque else "mismatch-verdict"
            return [PREPARE, *taskargs(task), "--" + name + ("-file" if opaque else ""),
                    verdict, "--" + name + "-sha256", pin(verdict) if vp is None else vp]

        def prep(task, code=0, installed=launch):
            return out(code, "NATIVE_056", PREPARE, *taskargs(task), installed=installed)

        ap, ap_raw = prep(a)
        bp, _ = prep(b)
        cp, cp_raw = prep(clarify, 2)
        need(ap["status"] == bp["status"] == "UNSENT" and cp["status"] == "CLARIFY"
             and ap["instruction_request"]["sha256"] != bp["instruction_request"]["sha256"]
             and ap["selected_sha256"] != bp["selected_sha256"], "DISTINCT_REQUESTS")
        need(prep(a, installed=prior)[1] == ap_raw, "056_091_PARITY")

        def produce(label, task, cases, code, packet):
            rule = put(label + "-policy.json", wire(policy("clearance", ["n"], *cases)), roles)
            files = dict(zip(ROLES, (baseline, proposal, rule)))
            pins = [item for role, f in files.items() for item in ("--" + role + "-sha256", pin(f))]
            paths = [item for role, f in files.items() for item in ("--" + role, f)]
            binding = dict(domain=H["DOM"], task_source_sha256=pin(task),
                           task_request_sha256=packet["instruction_request"]["sha256"],
                           verification_roles=[[role, pin(f)] for role, f in files.items()])
            bs = digest(wire(binding))
            args = ["--task-file", task, "--task-sha256", pin(task), *pins]
            prev, _ = out(0, label + "_PREVIEW", H["VERB"], "--binding-preview", *args)
            need(prev == dict(FLAGS, status="BINDING_PREVIEW", binding=binding, binding_sha256=bs),
                 label + "_BINDING")
            data, raw = out(code, label + "_EVALUATE", H["VERB"], "--bound-evaluate", *args,
                            "--expected-binding-sha256", bs, *paths)
            obs = H["H"]["observation"]
            expect = [dict(number=i, expected=e, baseline=obs(n + 11, e), candidate=obs(n - 4, e))
                      for i, ((n,), e) in enumerate(cases, 1)]
            need(raw == wire(data) + b"\n" and data["binding"] == binding
                 and data["binding_sha256"] == bs and data["cases"] == expect
                 and data["status"] == ("CANDIDATE_MISMATCH" if code == 3 else "CANDIDATE_MATCHED")
                 and all(data[k] is False for k in FLAGS), label + "_VERDICT")
            received = digest(raw)
            retained = put(label + "-verdict.json", raw)
            readargs = ["task-bound-verdict-readback", "--file", retained, "--expected-sha256", received]
            need(out(code, label + "_082", *readargs)[1] == raw
                 and out(code, label + "_091_082", *readargs, installed=prior)[1] == raw, label + "_EXACT")
            return retained, received, data, raw, readargs

        cases = (((5,), 1), ((-2,), -7))
        main_result = produce("mismatched", a, cases, 3, ap)
        different = produce("different", b, cases, 3, bp)
        matched = produce("matched", a, (((5,), 1), ((-2,), -6)), 0, ap)
        near = produce("near", a, tuple(((-180000000000000000 - i,), -190000000000000000 - i)
                                        for i in range(16)), 3, ap)
        large = produce("large", a, tuple(((-17000000000000000000 - i,), -18000000000000000000 - i)
                                          for i in range(16)), 3, ap)
        need(3950 < len(near[3]) <= 4096 < len(large[3]) <= 16384, "GENUINE_SIZE_ARMS")

        original_roles = sorted(roles.iterdir())
        for p in original_roles:
            p.rename(moved / p.name)
        need(not list(roles.iterdir()) and all(not p.exists() for p in original_roles), "ORIGINAL_ROLE_ABSENCE")

        verdict, verdict_pin, doc, raw, readargs = main_result
        need(out(3, "FRESH_082", *readargs)[1] == raw, "FRESH_082_EXACT")
        need(out(3, "FRESH_LARGE_082", *large[4])[1] == large[3], "PRESERVE_082_CAP")

        def canonical(value):
            return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                              separators=(",", ":")).encode("utf-8")

        def shadow_baseline(task, result, prepared, label):
            path, outer_pin, _, expected, _ = result
            opaque, opaque_bytes = out(0, label + "_060", *opts(task, path, outer_pin, opaque=True))
            need(out(0, label + "_091_060", *opts(task, path, outer_pin, opaque=True),
                     installed=prior)[1] == opaque_bytes, label + "_060_PARITY")
            ref = opaque["reference_only"]
            projection = {k: v for k, v in opaque.items() if k not in ("schema", "reference_only")}
            need(projection == prepared and ref == dict(role="reference_only",
                 source="manually_selected_local_file", origin="UNVERIFIED",
                 original_b64=base64.b64encode(expected).decode("ascii"), sha256=outer_pin),
                 label + "_UNCHANGED_W06_AND_EXACT_REFERENCE")
            return opaque_bytes

        # Selected files are all prepared before determining observed write deltas.
        variants = {}
        for field, other_value in (
            ("task_source_sha256", bp["selected_sha256"]),
            ("task_request_sha256", bp["instruction_request"]["sha256"]),
        ):
            mutated = json.loads(raw)
            mutated["binding"][field] = other_value
            mutated["binding_sha256"] = digest(wire(mutated["binding"]))
            variant = put(field + ".json", wire(mutated) + b"\n")
            variants[field] = variant
            r_args = ["task-bound-verdict-readback", "--file", variant, "--expected-sha256", pin(variant)]
            need(out(3, "SELF_CONSISTENT_" + field, *r_args)[1] == variant.read_bytes(),
                 "082_ACCEPTS_INDEPENDENTLY_REPINNED_" + field)
        profile = put("bad-profile.json", wire(dict(doc, profile_sha256="0" * 64)) + b"\n")
        misrole = json.loads(raw)
        misrole["binding"]["verification_roles"][0][1] = "0" * 64
        misrole["binding_sha256"] = digest(wire(misrole["binding"]))
        misrole_path = put("bad-role.json", wire(misrole) + b"\n")
        noncanonical = put("noncanonical.json", b" " + raw)
        no_lf = put("no-lf.json", raw[:-1])
        managed = put("task-result.json", raw)
        alias = selected / "task-hardlink.txt"
        before = snapshot(root)

        fallback = shadow_baseline(a, main_result, ap, "PRIMARY")
        positive, positive_bytes = out(0, "PRIMARY_092", *opts(a, verdict, verdict_pin))
        need(positive_bytes == fallback, "SAME_PLATFORM_RAW_PARITY")
        near_fallback = shadow_baseline(a, near, ap, "NEAR")
        need(out(0, "NEAR_092", *opts(a, *near[:2]))[1] == near_fallback, "NEAR_LIMIT_PARITY")
        shadow_baseline(a, different, ap, "WRONG_TASK_OPAQUE")
        shadow_baseline(b, main_result, bp, "REVERSED_WRONG_TASK_OPAQUE")

        refusals = []
        def refuse(label, args, installed=launch):
            got = run(*args, installed=installed)
            need(got.returncode == 2 and raw not in got.stdout and raw not in got.stderr,
                 label + "_REFUSAL_" + str(got.returncode))
            need(not got.stdout or json.loads(got.stdout) == HOLD, label + "_SAFE_HOLD")
            refusals.append(label)

        good = opts(a, verdict, verdict_pin)
        for label, argv in [
            ("different requirement", opts(a, *different[:2])),
            ("reversed distinct binding", opts(b, verdict, verdict_pin)),
            ("rebound source only", opts(a, variants["task_source_sha256"])),
            ("rebound request only", opts(a, variants["task_request_sha256"])),
            ("matched", opts(a, *matched[:2])),
            ("valid 082 over 4 KiB", opts(a, *large[:2])),
            ("bad raw digest", opts(a, verdict, "0" * 64)),
            ("noncanonical", opts(a, noncanonical)),
            ("no LF", opts(a, no_lf)),
            ("bad profile", opts(a, profile)),
            ("bad role with valid binding digest", opts(a, misrole_path)),
            ("relative", opts(a, Path(verdict.name), verdict_pin)),
            ("directory", opts(a, selected, verdict_pin)),
            ("managed", opts(a, managed)),
            ("installed launcher", opts(a, launch, pin(launch))),
            ("same path", opts(a, a)),
            ("missing digest", good[:-2]),
            ("duplicate selector", good + good[-4:-2]),
            ("mixed old reference", good + opts(a, verdict, opaque=True)[-4:]),
            ("mixed pipe", good + ["--stdin"]),
            ("mixed retain draft", good + ["--retain-draft"]),
        ]:
            refuse(label, argv)
        # Create the extra link only for this refusal. The inherited staged reader
        # correctly rejects any file with st_nlink != 1, including the task itself.
        os.link(a, alias)
        try:
            need(os.path.samestat(a.stat(), alias.stat()) and a.stat().st_nlink == 2,
                 "NATIVE_HARDLINK")
            refuse("native hardlink", opts(a, alias))
        finally:
            alias.unlink()
        need(a.stat().st_nlink == 1, "ORIGINAL_TASK_SINGLE_LINK_RESTORED")
        refuse("091 shipping option refusal", good, prior)
        clarify_args = opts(clarify, verdict, verdict_pin)
        need(out(2, "CLARIFY_092", *clarify_args)[1] == cp_raw, "EXACT_CLARIFY")

        # Existing 078 boot wrapper, separate runs. Positive verdict access and
        # separate role evaluation use independent positive controls.
        tracked = [[str(verdict), "retained"], [str(a), "task"], [str(clarify), "clarify"]]
        tracked += [[str(p), "role-original"] for p in original_roles]
        tracked += [[str(moved / p.name), "role-moved"] for p in original_roles]

        def trace(args, code, expected):
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-c", H["ENTRY_TRACE"], H["TRACER"],
                 json.dumps(tracked), "", str(launch), *map(str, args)],
                cwd=caller, env={"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {},
                stdin=subprocess.DEVNULL, capture_output=True, timeout=20,
            )
            prefix = H["TRACE_PREFIX"].encode()
            lines = result.stderr.splitlines()
            need(result.returncode == code and result.stdout == expected
                 and len(lines) == 1 and lines[0].startswith(prefix), "TRACE_EXECUTION")
            return json.loads(lines[0][len(prefix):])

        traced_positive = trace(good, 0, positive_bytes)
        traced_clarify = trace(clarify_args, 2, cp_raw)
        need(traced_positive == dict(paths=["task", "retained"], reads=["task", "retained"],
                                     opens=["task", "retained"], evaluation=0, drift_injected=False),
             "TRACE_POSITIVE_ONLY_TASK_VERDICT")
        need(traced_clarify == dict(paths=["clarify"], reads=["clarify"], opens=["clarify"],
                                    evaluation=0, drift_injected=False), "TRACE_CLARIFY_NO_VERDICT")
        need(before == snapshot(root) and not list(caller.iterdir()), "OBSERVED_STATE_UNCHANGED")
        need(installs == [snapshot(p) for p in (new, old)], "INSTALLED_STATE_UNCHANGED")
        print(json.dumps(dict(status=PASS, platform=platform, ordinary_or_nonroot=True,
            continuation_sha256=digest(canonical(positive)),
            stdout_sha256=digest(positive_bytes), verdict_sha256=verdict_pin,
            verdict_sizes=[len(raw), len(near[3]), len(large[3])],
            same_platform_060_and_092_stdout_equal=True, exact_clarify=True, refusals=refusals,
            genuine_078_real_ordered_cases=True, original_role_paths_absent=True,
            installed_and_fixture_bytes_unchanged=True, separately_instrumented=dict(
                positive=traced_positive, clarify=traced_clarify),
            os_wide_telemetry=False, same_byte_identity_drift_in_092_verified=False,
            **FLAGS), sort_keys=True))


if __name__ == "__main__":
    need(len(sys.argv) == 4, "EXPECTED_NEW_OLD_091_SCRATCH")
    main(*(Path(p).resolve(strict=True) for p in sys.argv[1:]))
