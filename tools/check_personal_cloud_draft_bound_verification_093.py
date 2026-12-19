"""093 native old/new file-capsule parity and scoped role-access witness."""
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
ROLES, FLAGS, VERB, HOLD = (H[k] for k in ("ROLES", "FLAGS", "VERB", "HOLD"))
PREP = "task-intent-prepare"
PASS = "INSTALLED_DRAFT_BOUND_VERIFICATION_093_PASS"
BAD = "0" * 64
# Wrap the named-path Python metadata APIs in the same installed child as 078.
# This adds a measured channel, not filesystem-wide or native API telemetry.
META = r"""
_w_seen["metadata"] = []
def _w_metadata(fn):
    def observe(path, *args, **kwargs):
        if isinstance(path, (str, bytes, _w_os.PathLike)):
            label = _w_labels.get(_w_key(_w_os.fsdecode(path)))
            if label is not None:
                _w_seen["metadata"].append(label)
        return fn(path, *args, **kwargs)
    return observe
_w_os.stat = _w_metadata(_w_os.stat)
_w_os.lstat = _w_metadata(_w_os.lstat)
"""
# A grammar refusal may never start the installed worker. Observe the
# actual launcher in that process and explicitly forbid worker bootstrap.
OUTER_INPUT = r"""
import json
import sys
_w_verification_paths = json.loads(sys.argv[1])
_w_drift_source = None
"""
OUTER_ENTRY = r"""
import runpy
import subprocess
_w_seen["bootstrap_attempted"] = False
def _w_forbid_bootstrap(*args, **kwargs):
    _w_seen["bootstrap_attempted"] = True
    raise AssertionError("093 wrong-length argument grammar reached worker bootstrap")
subprocess.run = _w_forbid_bootstrap
sys.argv = sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def need(condition, label):
    if not condition:
        raise RuntimeError("DRAFT_BINDING_093_" + label)


def main(new, old, scratch):
    need(new != old and new not in old.parents and old not in new.parents, "DISTINCT_INSTALLS")
    need(all(scratch != p and p not in scratch.parents and scratch.is_dir() for p in (new, old)),
         "EXTERNAL_SCRATCH")
    if os.name == "nt":
        need(ctypes.windll.shell32.IsUserAnAdmin() == 0, "ORDINARY_WINDOWS")
        platform = "windows"
    else:
        need(sys.platform == "linux" and os.geteuid() != 0, "NONROOT_LINUX")
        platform = "linux"
    launch, prior = (p / "preview" / "launch.py" for p in (new, old))
    need(launch.is_file() and prior.is_file(), "INSTALLED_LAUNCHERS")
    installs = [snapshot(p) for p in (new, old)]
    with tempfile.TemporaryDirectory(prefix="df093-", dir=scratch) as tmp:
        root = Path(tmp).resolve()
        caller, selected, roles, moved = (root / name for name in ("caller", "selected", "roles", "moved"))
        for folder in (caller, selected, roles, moved):
            folder.mkdir(mode=0o700)

        def put(name, data, folder=selected):
            path = folder / name
            path.write_bytes(data)
            return path

        def pin(path):
            return digest(path.read_bytes())

        def parsed(got, code, label):
            need(got.returncode == code and got.stdout.endswith(b"\n")
                 and len(got.stdout.splitlines()) == 1, label + "_EXIT_" + str(got.returncode))
            return json.loads(got.stdout), got.stdout

        def run(args, code, label, installed=launch):
            got = invoke(installed, caller, *args)
            need(not got.stderr, label + "_STDERR")
            return parsed(got, code, label)

        for installed in (launch, prior):
            doctor, _ = run(["doctor"], 0, "DOCTOR", installed)
            need(doctor == {"status": "INSTALLED_SOURCE_CONSISTENT",
                            "scope": "INSTALLED_SOURCE_RECORD_ONLY"}, "DOCTOR_SCOPE")

        goal = b"Goal: Compare public synthetic inventory counts.\r\n"
        a = put("task.txt", goal + b"Requirement: Keep the intake order.\r\n")
        b = put("task-other.txt", goal + b"Requirement: Display departures first.\r\n")
        unclear = put("task-clarify.txt", goal + b"Ambiguity: Which intake order?\r\n")
        literal = put("task-verbatim.txt", b"Count sample items without a structured header.\n")
        baseline = put("source.txt", b"def inventory(n):\r\n    return n + 8\r\n", roles)
        proposal = put("proposal.json", wire(dict(before="n + 8", after="n - 2")), roles)
        policies = {
            0: put("matched.json", wire(policy("inventory", ["n"], ((5,), 3), ((-2,), -4))), roles),
            3: put("mismatch.json", wire(policy("inventory", ["n"], ((5,), 3), ((-2,), -5))), roles),
        }
        tracked = [[str(p), label] for p, label in ((baseline, "baseline"), (proposal, "proposal"),
                   (policies[0], "policy"), (policies[3], "policy"))]

        def trace(args, code, label, raw, *, positive=False):
            outer = len(args) != (12 if args[1] == "--binding-preview" else 20)
            if outer:
                script = [OUTER_INPUT + H["TRACER"] + META + OUTER_ENTRY, json.dumps(tracked)]
            else:
                script = [H["ENTRY_TRACE"], H["TRACER"] + META, json.dumps(tracked), ""]
            got = subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-c", *script, str(launch), *map(str, args)],
                cwd=caller, env={"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {},
                stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
            _, observed = parsed(got, code, label + "_TRACE")
            prefix = H["TRACE_PREFIX"].encode()
            lines = got.stderr.splitlines()
            need(observed == raw and len(lines) == 1 and lines[0].startswith(prefix), label + "_TRACE_MARKER")
            row = json.loads(lines[0][len(prefix):])
            metadata = row.pop("metadata")
            if outer:
                need(row.pop("bootstrap_attempted") is False and code == 2 and not positive,
                     label + "_OUTER_GRAMMAR_ONLY")
            visits = list(ROLES) if positive else []
            need(row == dict(paths=visits, reads=visits, opens=visits,
                             evaluation=4 if positive else 0, drift_injected=False), label + "_TRACE")
            need(set(metadata) == set(visits), label + "_SCOPED_METADATA")
            return dict(row, metadata=metadata, trace_scope="outer_launcher" if outer else "installed_worker")

        def prep_args(task):
            return [PREP, "--file", task, "--sha256", pin(task)]

        caps, packets = {}, {}
        for label, task in (("first", a), ("other", b)):
            args = prep_args(task)
            packet, raw = run(args, 0, label + "_ORIGINAL")
            need(run(args, 0, label + "_PRIOR_ORIGINAL", prior)[1] == raw, label + "_056_PARITY")
            cap, cap_raw = run([*args, "--retain-draft"], 0, label + "_091")
            need(run([*args, "--retain-draft"], 0, label + "_PRIOR_091", prior)[1] == cap_raw,
                 label + "_091_NATIVE_PARITY")
            need(packet["status"] == "UNSENT" and packet["representation"] == "structured"
                 and packet["selected_sha256"] == pin(task)
                 and cap == dict(schema="DF-LOCAL-DRAFT/1", source_b64=base64.b64encode(task.read_bytes()).decode("ascii"),
                                 source_sha256=pin(task), prepared_sha256=digest(wire(packet))),
                 label + "_NATIVE_CAPSULE")
            packets[label] = packet, raw
            caps[label] = put(label + ".capsule", cap_raw)
        need(pin(a) != pin(b) and packets["first"][0]["instruction_request"]["sha256"] !=
             packets["other"][0]["instruction_request"]["sha256"] and pin(caps["first"]) != pin(caps["other"]),
             "TWO_SAME_GOAL_DISTINCT_TASKS")

        def fs(task):
            return ["--task-file", task, "--task-sha256", pin(task)]

        def cs(capsule, sha=None):
            return ["--draft-capsule", capsule, "--draft-capsule-sha256", sha or pin(capsule)]

        def opts(code):
            material = dict(zip(ROLES, (baseline, proposal, policies[code])))
            pins = {role: pin(path) for role, path in material.items()}
            return ([item for role in ROLES for item in ("--" + role + "-sha256", pins[role])],
                    [item for role in ROLES for item in ("--" + role, material[role])], pins)

        obs = H["H"]["observation"]
        records = {}
        for label, task in (("first", a), ("other", b)):
            for code in ((0, 3) if label == "first" else (0,)):
                pins, paths, pin_map = opts(code)
                binding = dict(domain=H["DOM"], task_source_sha256=pin(task),
                               task_request_sha256=packets[label][0]["instruction_request"]["sha256"],
                               verification_roles=[[role, pin_map[role]] for role in ROLES])
                binding_pin = digest(wire(binding))
                pv_args = [VERB, "--binding-preview", *fs(task), *pins]
                ev_args = [VERB, "--bound-evaluate", *fs(task), *pins,
                           "--expected-binding-sha256", binding_pin, *paths]
                pv, pv_raw = run(pv_args, 0, "OLD_FILE_PREVIEW", prior)
                verdict, vr_raw = run(ev_args, code, "OLD_FILE_VERDICT", prior)
                need(run(pv_args, 0, "NEW_FILE_PREVIEW")[1] == pv_raw and
                     run(ev_args, code, "NEW_FILE_VERDICT")[1] == vr_raw, "FILE_MODE_RAW_PARITY")
                expected = -4 if code == 0 else -5
                need(pv == dict(FLAGS, status="BINDING_PREVIEW", binding=binding, binding_sha256=binding_pin)
                     and verdict["binding"] == binding and verdict["binding_sha256"] == binding_pin
                     and verdict["status"] == ("CANDIDATE_MATCHED" if code == 0 else "CANDIDATE_MISMATCH")
                     and verdict["cases"] == [
                        dict(number=1, expected=3, baseline=obs(13, 3), candidate=obs(3, 3)),
                        dict(number=2, expected=expected, baseline=obs(6, expected), candidate=obs(-4, expected))]
                     and all(verdict[k] is False for k in FLAGS), "ORDERED_REAL_VERDICTS")
                records[label, code] = pv_raw, vr_raw, binding_pin, verdict

        prior_verdict = put("prior-mismatch.json", records["first", 3][1])
        reference = put("reference.txt", b"Public synthetic arithmetic reference.\n")
        opaque = [*prep_args(a), "--reference-file", reference, "--reference-sha256", pin(reference)]
        ref_capsule, ref_bytes = run([*opaque, "--emit-reference-draft-capsule"], 0, "ACTUAL_091_REFERENCE_CAPSULE")
        need(ref_capsule["schema"] == "DF.W06.SELECTED_REFERENCE_DRAFT/1", "REFERENCE_CAPSULE_TYPE")
        variants = {"reference-capsule": put("reference.capsule", ref_bytes),
                    "mismatch-verdict": prior_verdict}
        for k, args in (("reference-packet", opaque),
                        ("continuation-packet", [*prep_args(a), "--mismatch-verdict", prior_verdict,
                                                 "--mismatch-verdict-sha256", pin(prior_verdict)])):
            doc, raw = run(args, 0, "NATIVE_" + k, prior)
            need(doc["status"] == "UNSENT" and run(args, 0, "COMPAT_" + k)[1] == raw, k + "_UNCHANGED")
            variants[k] = put(k + ".json", raw)
        for label, task in (("clarify", unclear), ("verbatim", literal)):
            doc, raw = run(prep_args(task), 2 if label == "clarify" else 0, label + "_PREPARE")
            need(doc["status"] == "CLARIFY" if label == "clarify" else doc["representation"] == "verbatim",
                 label + "_ACTUAL_INPUT")
            variants[label] = put(label + ".json", raw)
        # Independently pin each malformed byte sequence before exercising refusal.
        cap_bytes = caps["first"].read_bytes()
        outer = json.loads(cap_bytes)
        modifications = {
            "noncanonical": b" " + cap_bytes,
            "bad-base64": wire(dict(outer, source_b64="!!!!")),
            "bad-source-digest": wire(dict(outer, source_sha256=BAD)),
            "bad-prepared-digest": wire(dict(outer, prepared_sha256=BAD)),
            "bare-cr": wire(outer) + b"\r",
        }
        variants.update({k: put(k + ".capsule", raw) for k, raw in modifications.items()})
        endings = [put("ending-" + k, wire(outer) + raw) for k, raw in
                   (("none", b""), ("lf", b"\n"), ("crlf", b"\r\n"))]

        old_file_args = fs(a)
        for task in (a, b):
            task.rename(moved / task.name)
            need(not task.exists(), "ORIGINAL_TASK_MOVED")
        for label, cap in caps.items():
            receive = [PREP, *cs(cap)]
            need(run(receive, 0, "NEW_091_RECEIVER")[1] == packets[label][1]
                 and run(receive, 0, "OLD_091_RECEIVER", prior)[1] == packets[label][1], "091_BYTESTABLE")

        retained = {code: selected / ("new-verdict-" + str(code) + ".json") for code in (0, 3)}
        before = snapshot(root)
        positive_trace = {}
        for (label, code), (pv_raw, vr_raw, bp, _) in records.items():
            pins, paths, _ = opts(code)
            preview = [VERB, "--binding-preview", *cs(caps[label]), *pins]
            evaluate = [VERB, "--bound-evaluate", *cs(caps[label]), *pins, "--expected-binding-sha256", bp, *paths]
            need(run(preview, 0, label + "_CAPSULE_PREVIEW")[1] == pv_raw and
                 run(evaluate, code, label + "_CAPSULE_EVALUATION")[1] == vr_raw, "CAPSULE_SAME_PLATFORM_PARITY")
            trace(preview, 0, label + "_NO_ROLE_PREVIEW", pv_raw)
            positive_trace[label + "_" + str(code)] = trace(evaluate, code, label + "_EVALUATION", vr_raw, positive=True)
            if label == "first":
                retained[code].write_bytes(vr_raw)
                readback = ["task-bound-verdict-readback", "--file", retained[code],
                            "--expected-sha256", digest(vr_raw)]
                need(run(readback, code, "NEW_082")[1] == vr_raw and
                     run(readback, code, "OLD_082", prior)[1] == vr_raw, "082_EXACT")
        for p in retained.values():
            p.unlink()

        pins, paths, _ = opts(0)
        bp = records["first", 0][2]
        pv_raw = records["first", 0][0]
        for cap in endings:
            need(run([VERB, "--binding-preview", *cs(cap), *pins], 0, "WIRE_ENDING")[1] == pv_raw,
                 "VALID_WIRE_ENDING")
        for suffix in ("--binding-preview", "--bound-evaluate"):
            args = [VERB, suffix, *cs(caps["first"]), *pins]
            if suffix == "--bound-evaluate":
                args.extend(("--expected-binding-sha256", bp, *paths))
            need(run(args, 2, "OLD_OPTION_REFUSAL", prior)[0] == HOLD, "OLD_REFUSES_NEW_OPTION")

        def ev(source, role_pins=pins, binding=bp):
            return [VERB, "--bound-evaluate", *source, *role_pins, "--expected-binding-sha256", binding, *paths]

        good = cs(caps["first"])
        negative = {
            "outer-pin": ev(cs(caps["first"], BAD)),
            "other-real-capsule-old-binding": ev(cs(caps["other"])),
            "different-policy-pin": ev(good, opts(3)[0]),
            "wrong-expected-binding": ev(good, binding=BAD),
            "mixed-selectors": ev([*good, *old_file_args]),
            "missing-capsule-pin": ev(good[:2]),
            "missing-capsule-path": ev(good[2:]),
            "duplicate-path": ev([*good, *good[:2]]),
            "malformed-outer-pin": ev(cs(caps["first"], "bad-pin")),
            "preview-role-path-forbidden": [VERB, "--binding-preview", *good, *pins, *paths],
        }
        negative.update({label: ev(cs(cap)) for label, cap in variants.items()})
        refused = []

        def reject(label, argv):
            row, raw = run(argv, 2, label)
            need(row == HOLD, label + "_TYPED_HOLD")
            trace(argv, 2, label, raw)
            refused.append(label)

        for label, argv in negative.items():
            reject(label, argv)
        # Real hardlink created only for its own refusal, not during positives.
        alias = selected / "capsule-hardlink.capsule"
        os.link(caps["first"], alias)
        try:
            need(os.path.samestat(caps["first"].stat(), alias.stat()) and caps["first"].stat().st_nlink == 2,
                 "REAL_CAPSULE_HARDLINK")
            reject("capsule-hardlink", ev(cs(alias)))
        finally:
            alias.unlink()
        need(caps["first"].stat().st_nlink == 1 and snapshot(root) == before
             and not list(caller.iterdir()), "FIXTURE_BYTES_UNCHANGED")
        need(installs == [snapshot(p) for p in (new, old)], "INSTALL_BYTES_UNCHANGED")
        result = dict(FLAGS, status=PASS, platform=platform, ordinary_or_nonroot=True,
                      verification_sha256=digest(wire(records["first", 3][3])),
                      genuine_same_goal_tasks=2, same_platform_raw_parity=True, exact_082=True,
                      original_task_paths_absent=True, old_option_refusal=True, retained_091_060_092=True,
                      match_exit=0, mismatch_exit=3, measured_zero_role_access=refused,
                      outer_grammar_refusals=[label for label, argv in negative.items()
                                             if len(argv) != (12 if argv[1] == "--binding-preview" else 20)],
                      positive_controls=positive_trace, os_wide_telemetry=False,
                      observed_install_and_fixture_bytes_unchanged=True)
        print(wire(result).decode("ascii"))


if __name__ == "__main__":
    need(len(sys.argv) == 4, "EXPECTED_NEW_OLD_SCRATCH")
    main(*(Path(value).resolve(strict=True) for value in sys.argv[1:]))
