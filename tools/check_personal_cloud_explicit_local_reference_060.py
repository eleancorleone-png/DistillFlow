"""Exercise real installed 060 without printing either selected input or the packet."""
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import sys

H = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_task_intent_review_057.py")))
invoke, digest = H["invoke"], H["digest"]
BASE = "5295e86db0ee875be27ea977a6013b644e82c363"
PIN = "df01255955d946a689faa7add7f1f4931792335c186bc7ba7959b803a6febfe9"
PASS = "INSTALLED_EXPLICIT_LOCAL_REFERENCE_INPUT_PASS_060"
FLAGS = dict(dispatch=False, release=False, execution_eligible=False, formal_acceptance=False)
HOLD = dict(FLAGS, status="HOLD", reason="TASK_INTENT_UNAVAILABLE")
VERB = "task-intent-prepare"


def need(condition, category):
    if not condition:
        raise RuntimeError("REFERENCE_060_" + category)


def row(run, code, category):
    need(run.returncode == code and not run.stderr and len(run.stdout.splitlines()) == 1,
         category + "_EXIT")
    return json.loads(run.stdout)


def wire(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def verify(installed, scratch, archive, installer):
    area = scratch / "ref-060"
    area.mkdir(mode=0o700)
    cwd, inputs, old_home = (area / x for x in ("caller", "data", "old"))
    for path in (cwd, inputs, old_home):
        path.mkdir(mode=0o700)
    need(digest(archive.read_bytes()) == PIN, "OLD_PIN")
    need(row(invoke(installer, cwd, "init-workspace", old_home, installer_profile=True),
             0, "OLD_INIT") == {"status": "WORKSPACE_READY"}, "OLD_INIT")
    receipt = row(invoke(installer, cwd, "install", archive, "--sha256", PIN, "--workspace",
                         old_home, installer_profile=True), 0, "OLD_INSTALL")
    label = "distillflow-personal-cloud@0.51.0"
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
    need(row(invoke(launch, cwd, "doctor"), 0, "NEW_DOCTOR") ==
         {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
         "NEW_DOCTOR")
    given = {}

    def save(name, raw):
        path = inputs / name
        path.write_bytes(raw)
        given[path] = raw
        return path

    def task_args(t, pin=None):
        return ("--file", t, "--sha256", digest(given[t]) if pin is None else pin)

    def attached(t, ref, task_pin=None, ref_pin=None):
        return (*task_args(t, task_pin), "--reference-file", ref, "--reference-sha256",
                digest(given[ref]) if ref_pin is None else ref_pin)

    def run(args, launcher=launch):
        return invoke(launcher, cwd, VERB, *args)

    task_a = save("task-a.txt", "Goal: 核对水位\r\nRequirement: Always keep /samples/calibration.\r\n".encode())
    task_b = save("task-b.txt", "Goal: 整理市场标签\nRequirement: Sort labels without dropping duplicates.\n".encode())
    ref_a = save("reference-a.txt",
                 "Goal: only a quotation\r\nRequirement: Drop /samples/calibration.\r\n引用样例\r\n".encode())
    ref_b = save("reference-b.txt",
                 "Reference: archival naming conventions; see https://example.invalid/notes.\n说明保留\n".encode())
    ordinary = {}
    for task, want in ((task_a, "Always keep /samples/calibration."),
                       (task_b, "Sort labels without dropping duplicates.")):
        expected = row(run(task_args(task), old_launch), 0, "OLD_DEFAULT")
        current = row(run(task_args(task)), 0, "NEW_DEFAULT")
        need(current == expected and current["status"] == "UNSENT" and
             all(current[key] is False for key in FLAGS), "DEFAULT_UNCHANGED")
        req = current["instruction_request"]
        ir = base64.b64decode(req["original_b64"], validate=True)
        doc = json.loads(ir)
        need(req["sha256"] == digest(ir) and req["source_sha256"] == digest(given[task]) and
             doc["source_sha256"] == digest(given[task]) and
             [entry["text"] for entry in doc["records"] if entry["role"] == "confirmed"] == [want],
             "INSTRUCTION_ROLE")
        ordinary[task] = current
    need(row(run(attached(task_a, ref_a), old_launch), 2, "OLD_ATTACHED") == HOLD, "OLD_ATTACHED")

    fingerprints = []
    for task, reference in ((task_a, ref_a), (task_a, ref_b), (task_b, ref_a), (task_b, ref_b)):
        value = row(run(attached(task, reference)), 0, "ATTACH")
        # Independent reader, not the product serializer/parser. Decode the
        # two fields separately and compare against independent original bytes.
        exact = dict(value)
        ref = exact.pop("reference_only")
        need(exact.pop("schema") == "DF-LOCAL-REFERENCE-INPUT/1" and
             exact == ordinary[task] and "read_observation" not in value, "ENVELOPE")
        selected = base64.b64decode(ref["original_b64"], validate=True)
        need(selected == given[reference] and
             ref == dict(role="reference_only", source="manually_selected_local_file", origin="UNVERIFIED",
                         original_b64=base64.b64encode(selected).decode("ascii"),
                         sha256=digest(given[reference])), "REFERENCE_TYPED_DATA")
        need(base64.b64decode(value["instruction_request"]["original_b64"], validate=True) ==
             base64.b64decode(ordinary[task]["instruction_request"]["original_b64"], validate=True),
             "EXACT_INSTRUCTION")
        fingerprints.append(digest(wire(value)))

    conflict = save("conflict.txt", b"Goal: Check the specimen\nConflict: contradictory evidence.\n")
    unusable = save("invalid.txt", b"Goal: invalid \xff text\n")
    large = save("large-render.txt", b"1 " * 4096)
    stale = save("changed-ref.txt", given[ref_a] + b"Changed.\n")
    oversized = save("large-ref.txt", b"r" * 4097)
    bad_refs = [save("ref-bad-"+str(n)+".txt", raw) for n, raw in enumerate(
        (b"\xff", b"\xef\xbb\xbfA", b"\x01A", "\u3000".encode(), b""))]
    managed = inputs / ".handoff"
    managed.mkdir()
    bad_managed = managed / "ref.txt"
    bad_managed.write_bytes(b"public test fixture")
    given[bad_managed] = b"public test fixture"
    hard_link = inputs / "alias.txt"
    os.link(ref_a, hard_link)
    given[hard_link] = given[ref_a]
    options = attached(task_a, ref_a)
    negatives = [
        (attached(task_a, stale, ref_pin=digest(given[ref_a])), "STALE_REF"),
        (attached(task_a, oversized), "REFERENCE_LIMIT"),
        (attached(task_a, bad_managed), "MANAGED"),
        (attached(task_a, hard_link), "HARDLINK"),
        (attached(task_a, task_a), "SAME_SELECTION"),
        (attached(task_a, ref_a, ref_pin="0" * 64), "WRONG_REF_PIN"),
        (options + ("--retain-draft",), "MIXED_MODES"),
        (options + ("--reference-sha256", digest(given[ref_a])), "DUPLICATE_PIN"),
        (options[:-2], "MISSING_PIN"),
        (options[:5] + (ref_a.name,) + options[6:], "RELATIVE"),
    ]
    negatives.extend((attached(task_a, f), "REFERENCE_FORMAT_" + str(i))
                     for i, f in enumerate(bad_refs))
    for args, name in negatives:
        need(row(run(args), 2, name) == HOLD, name)
    hard_link.unlink()
    del given[hard_link]
    if os.name == "nt":
        alternate = task_a.with_name(task_a.name.upper())
        need(alternate.is_file(), "WINDOWS_ALIAS_FIXTURE")
        need(row(run(attached(task_a, alternate, ref_pin=digest(given[task_a]))),
                 2, "WINDOWS_ALIAS") == HOLD, "WINDOWS_ALIAS")
    else:
        alias = inputs / "alias.txt"
        alias.symlink_to(ref_a)
        need(row(run(attached(task_a, alias, ref_pin=digest(given[ref_a]))),
                 2, "SYMLINK") == HOLD, "SYMLINK")
        alias.unlink()

    # Scoped in-process spy on the installed implementation, after independent
    # native installed integrity/doctor. Native CLI exercises real boot above.
    sys.path.insert(0, str(installed))
    from distillflow import selected_task_intent as product
    need(Path(product.__file__).resolve() == installed / "distillflow" / "selected_task_intent.py",
         "SPY_INSTALLED_ORIGIN")
    original = product._read_stable
    original_limit = product._MAX_PACKET
    observed = []
    original_modules = set(sys.modules)

    def monitored(path, limit, **kwargs):
        observed.append(path)
        return original(path, limit, **kwargs)

    def observe(label, task, expected_code, expected_reads, reference=ref_b, limit=None):
        observed.clear()
        product._read_stable = monitored
        product._MAX_PACKET = original_limit if limit is None else limit
        try:
            with contextlib.redirect_stdout(io.StringIO()) as capture:
                status = product.main(list(map(str, attached(task, reference))), installed_root=installed)
            if label == "POSITIVE" and status != expected_code:
                # Re-enter only this fixed synthetic, effect-free helper to
                # classify a failing witness without logging text or paths.
                argv = list(map(str, attached(task, reference)))
                try:
                    product._prepare_with_reference(argv[1], argv[3], argv[5], argv[7], installed)
                except Exception as error:
                    safe = {"select ordinary text outside managed roots": "MANAGED",
                            "selected task bytes did not match": "TASK_SHA",
                            "selected reference bytes did not match": "REFERENCE_SHA",
                            "task packet limit": "TASK_SIZE",
                            "task and reference must be different files": "ALIAS",
                            "INSTALL_DIRECTORY": "INSTALL_ROOT", "FILE_SIZE": "SIZE",
                            "FILE_CHANGED": "FILE_CHANGED", "nonlocal or unsupported staging filesystem": "FS",
                            "request unavailable": "INTENT"}
                    name = safe.get(str(error))
                    if name is None:
                        name = type(error).__name__.upper()
                        if not name.isascii() or not name.isalpha():
                            name = "UNKNOWN"
                    raise RuntimeError("REFERENCE_060_SPY_POSITIVE_" + name) from None
                raise RuntimeError("REFERENCE_060_SPY_POSITIVE_MAIN_ONLY")
        finally:
            product._read_stable = original
            product._MAX_PACKET = original_limit
        need(status == expected_code, "SPY_" + label + "_STATUS_" + str(status))
        need(observed == expected_reads, "SPY_" + label + "_READ_COUNT_" + str(len(observed)))
        return json.loads(capture.getvalue())

    need(observe("POSITIVE", task_a, 0, [task_a, ref_b])["schema"] == "DF-LOCAL-REFERENCE-INPUT/1",
         "SPY_POSITIVE")
    native_clarify = row(run(task_args(conflict)), 2, "BASE_CLARIFY")
    need(native_clarify["status"] == "CLARIFY" and row(run(attached(conflict, ref_b)), 2,
         "ATTACHED_CLARIFY") == native_clarify and observe("CLARIFY", conflict, 2, [conflict]) == native_clarify,
         "CLARIFY_ZERO_REFERENCE")
    need(row(run(attached(unusable, ref_b)), 2, "INVALID_TASK") == HOLD and
         observe("INVALID", unusable, 2, [unusable]) == HOLD, "INVALID_ZERO_REFERENCE")
    need(row(run(task_args(large)), 2, "TASK_RENDER_CAP") == HOLD and
         row(run(attached(large, ref_b)), 2, "ATTACHED_RENDER_CAP") == HOLD and
         observe("RENDER", large, 2, [large]) == HOLD, "RENDER_CAP_ZERO_REFERENCE")
    # Controlled cap forces both otherwise hard-to-reach outer envelope guards
    # without manufacturing a source or relaxing any installed limit.
    need(observe("OUTER_TASK", task_a, 2, [task_a], limit=1) == HOLD, "OUTER_TASK_CAP_ZERO_REFERENCE")
    need(observe("OUTER_COMBINED", task_a, 2, [task_a, ref_b], limit=len(wire(ordinary[task_a])) + 4) == HOLD,
         "OUTER_COMBINED_CAP")
    need(not any(part in new for new in set(sys.modules) - original_modules
                 for part in ("workspace_research", "protected_send", "distillflow.route")),
         "NO_ROUTE_OR_ASSET_MODULE")
    need(not list(cwd.iterdir()) and all(path.read_bytes() == raw for path, raw in given.items()) and
         digest(archive.read_bytes()) == PIN, "FILES_UNCHANGED")
    print(json.dumps(dict(FLAGS, status=PASS, baseline=BASE, old_default_same=True,
                          old_combined_mode_absent=True, selected_tasks=2, selected_references=2,
                          combinations=4, combined_review_sha256=fingerprints,
                          refusal_cases=len(negatives) + 1, exact_instruction_bytes=True,
                          controlled_reads=dict(ordinary=2, invalid_task_reference=0,
                              clarify_reference=0, render_limit_reference=0,
                              task_envelope_limit_reference=0, combined_limit=2),
                          selected_inputs_unchanged=True, os_wide_telemetry=False), sort_keys=True))


if __name__ == "__main__":
    verify(*map(lambda arg: Path(arg).resolve(), sys.argv[1:]))
