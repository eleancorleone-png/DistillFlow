"""Exercise newly authored texts via the installed 056 launcher, not the W06 library."""
from base64 import b64decode
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

BASE = "55ffef803b64c889079d28117591a4e0173e150c"
PIN = "31973e52ee4306926d5524994916fa5a892006d0b7dce0aa959bb4b1668634e1"
PASS = "INSTALLED_SELECTED_TASK_TEXT_PASS_056"
FALSE = dict(dispatch=False, release=False, execution_eligible=False, formal_acceptance=False)


def need(ok, why):
    if not ok:
        raise RuntimeError("TEXT_056_" + why)


def digest(raw):
    return sha256(raw).hexdigest()


def invoke(launcher, cwd, *args, installer_profile=False):
    env = {"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}
    # The installer must resolve the actual standard user's home. Do not use
    # this environment exception for the installed offline task entry point.
    if installer_profile and os.name == "nt":
        env.update({k: os.environ[k] for k in ("USERPROFILE", "HOMEDRIVE", "HOMEPATH")
                    if k in os.environ})
    return subprocess.run(
        [sys.executable, "-I", "-B", "-S", str(launcher), *map(str, args)],
        cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=15,
    )


def check_json(run, code, context):
    need(run.returncode == code and not run.stderr and len(run.stdout.splitlines()) == 1,
         context + "_EXIT")
    return json.loads(run.stdout)


def request(run, original, pin, mode, records, literals):
    row = check_json(run, 0, mode.upper())
    need(set(row) == set(FALSE) | {"status", "origin", "selected_sha256", "representation", "instruction_request"}
         and all(row.get(k) is False for k in FALSE)
         and row["status"] == "UNSENT" and row["origin"] == "UNVERIFIED"
         and row["selected_sha256"] == pin and row["representation"] == mode,
         "UNSENT_ENVELOPE")
    req = row["instruction_request"]
    rendered = b64decode(req["original_b64"], validate=True)
    need(set(req) == {"original_b64", "sha256", "source_sha256"}
         and req["source_sha256"] == pin and req["sha256"] == digest(rendered),
         "EXACT_HASHES")
    doc = json.loads(rendered)
    need(set(doc) == {"schema_version", "task_id", "source_sha256", "records", "protected_spans", "ambiguities"}
         and doc["task_id"] == "selected-local-task" and doc["schema_version"] == "1"
         and doc["source_sha256"] == pin and doc["ambiguities"] == [],
         "W06_IR")
    expected = []
    for role, raw in records:
        offset = original.index(raw)
        expected.append(dict(role=role, text=raw.decode("utf-8"), ranges=[[offset, offset + len(raw)]]))
    need(doc["records"] == expected, "ORIGINAL_ROLES_RANGES")
    actual_atoms = set()
    for item in doc["protected_spans"]:
        need(set(item) == {"kind", "start", "end", "sha256", "bytes_b64"}, "ATOM_SHAPE")
        a, b = item["start"], item["end"]
        fragment = original[a:b]
        need(0 <= a < b <= len(original) and b64decode(item["bytes_b64"], validate=True) == fragment
             and item["sha256"] == digest(fragment), "ATOM_ORIGINAL_BYTES")
        actual_atoms.add((item["kind"], fragment))
    need(set(records + literals) <= actual_atoms, "EXPECTED_ATOMS")
    return req["sha256"]


def main(installed, scratch, baseline, installer):
    area = scratch / "task-text-056"
    area.mkdir(mode=0o700)
    files_dir = area / "selected"
    files_dir.mkdir(mode=0o700)
    cwd = area / "caller"
    cwd.mkdir(mode=0o700)
    launcher = installed / "preview/launch.py"
    old = area / "old-workspace"
    old.mkdir(mode=0o700)
    need(digest(baseline.read_bytes()) == PIN, "BASELINE_ARCHIVE")
    init = invoke(installer, cwd, "init-workspace", old, installer_profile=True)
    need(check_json(init, 0, "BASELINE_INIT") == {"status": "WORKSPACE_READY"}, "BASELINE_INIT")
    install = invoke(installer, cwd, "install", baseline, "--sha256", PIN,
                     "--workspace", old, installer_profile=True)
    receipt = check_json(install, 0, "BASELINE_INSTALL")
    name = "distillflow-personal-cloud@0.47.0"
    need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED" and receipt["workspace_relative_path"] == name
         and receipt["sha256"] == PIN, "BASELINE_RECEIPT")
    old_install = old / name
    provenance = json.loads((old_install / "SOURCE-PROVENANCE.json").read_text(encoding="utf-8"))
    need(provenance["candidate_commit"] == BASE, "BASELINE_SOURCE")
    historical = old_install / "preview/launch.py"
    doctor = invoke(historical, cwd, "doctor")
    need(check_json(doctor, 0, "BASELINE_DOCTOR") ==
         {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
         "BASELINE_DOCTOR")

    goal = "整理市集库存".encode("utf-8")
    confirmed = b"Keep /exports/weekly and return 48 ms."
    inferred = b"Prefer cached headers in " + bytes([96]) + b"warehouse" + bytes([96]) + b"."
    suggested = "先显示编号".encode("utf-8")
    first = (b"Goal: " + goal + b"\r\nRequirement: " + confirmed + b"\r\nInference: " + inferred
             + b"\r\nSuggestion: " + suggested + b"\r\n")
    second = "Write a thumbnail caption for the aurora photo.\r\nKeep the phrase half light unchanged.\r\n".encode()
    paths = {}
    def material(name, raw):
        path = files_dir / (name + ".txt")
        path.write_bytes(raw)
        paths[path] = raw
        return path

    label_path = material("labeled", first)
    plain_path = material("caption", second)
    def call(path, pin):
        return invoke(launcher, cwd, "task-intent-prepare", "--file", path, "--sha256", pin)
    def reject(run, label):
        row = check_json(run, 2, label)
        need(row == dict(status="HOLD", reason="TASK_INTENT_UNAVAILABLE", **FALSE), label + "_REDACTION")
    def clarify(raw, label, spans):
        path = material(label, raw)
        row = check_json(call(path, digest(raw)), 2, label)
        need(row == dict(status="CLARIFY", reason="CONFLICTING_OR_UNSPECIFIED_INTENT",
                         clarification_ranges=spans, **FALSE), label + "_COORDINATES")

    original_args = ["task-intent-prepare", "--file", label_path, "--sha256", digest(first)]
    before = invoke(historical, cwd, *original_args)
    need(before.returncode == 2 and not before.stdout and b"invalid choice" in before.stderr, "BASELINE_NO_VERB")
    a = request(call(label_path, digest(first)), first, digest(first), "structured",
                [("goal", goal), ("confirmed", confirmed), ("inferred", inferred), ("suggested", suggested)],
                [("path", b"/exports/weekly"), ("number", b"48 ms"), ("code", bytes([96]) + b"warehouse" + bytes([96]))])
    b = request(call(plain_path, digest(second)), second, digest(second), "verbatim",
                [("verbatim", second)], [])
    modified = second.replace(b"half light", b"morning haze")
    plain_path.write_bytes(modified)
    paths[plain_path] = modified
    reject(call(plain_path, digest(second)), "STALE_PIN")
    c = request(call(plain_path, digest(modified)), modified, digest(modified), "verbatim",
                [("verbatim", modified)], [])
    need(len({a, b, c}) == 3, "INPUT_CHANGES_OUTPUT")
    for tag, value in [(b"Ambiguity", b"Use which export?"), (b"Conflict", b"Retain or replace the chart?")]:
        raw = b"Goal: audit inventory\n" + tag + b": " + value + b"\n"
        start = raw.index(value)
        clarify(raw, tag.decode(), [[start, start + len(value)]])
    yes, no = b"Do publish rows", b"Do not publish rows"
    opposite = b"Goal: compare inventory\r\nRequirement: " + yes + b"\r\nRequirement: " + no + b"\r\n"
    clarify(opposite, "OPPOSITE", [[opposite.index(x), opposite.index(x) + len(x)] for x in (yes, no)])
    labels = ["STALE_PIN"]
    for label, raw in {
        "MIXED_CONFLICT": b"Goal: Compare notes\nFree form detail\nConflict: Keep or discard?\n",
        "MIXED_AMBIGUITY": b"Goal: Compare notes\n\nAmbiguity: Which one?\n",
        "INVALID_UTF8": b"Goal: \xff\n",
        "C0": b"Look at totals\x00now.",
        "C1": "Count\u0085invoices".encode("utf-8"),
        "BOM": b"\xef\xbb\xbfGoal: compare\n",
        "UNICODE_SPACE": "\u2002 \u3000\r\n".encode("utf-8"),
        "EMPTY": b"",
        "INPUT_LIMIT": b"x" * 8193,
        "OUTPUT_LIMIT": b"1 " * 4096,
    }.items():
        reject(call(material(label, raw), digest(raw)), label)
        labels.append(label)
    link = files_dir / "link.txt"
    os.link(label_path, link)
    reject(call(link, digest(first)), "HARDLINK")
    link.unlink()
    labels.append("HARDLINK")
    if os.name != "nt":
        link.symlink_to(label_path)
        reject(call(link, digest(first)), "SYMLINK")
        link.unlink()
        labels.append("SYMLINK")
    for marker in (".git", ".distillflow", ".handoff"):
        parent = files_dir / ("controlled-" + marker[1:])
        parent.mkdir()
        (parent / marker).mkdir()
        controlled = parent / "task.txt"
        controlled.write_bytes(first)
        paths[controlled] = first
        reject(call(controlled, digest(first)), "MANAGED_TREE")
        labels.append("MANAGED_" + marker[1:].upper())
    receipt_named = files_dir / "integration-receipt.json"
    receipt_named.write_bytes(first)
    paths[receipt_named] = first
    reject(call(receipt_named, digest(first)), "MANAGED_RECEIPT_NAME")
    labels.append("MANAGED_RECEIPT_NAME")
    in_install = installed / "SOURCE-PROVENANCE.json"
    reject(call(in_install, digest(in_install.read_bytes())), "INSTALL_TREE")
    labels.append("INSTALL_TREE")
    for label, args in {
        "RELATIVE": ("--file", label_path.name, "--sha256", digest(first)),
        "WRONG_PIN": ("--file", label_path, "--sha256", "0" * 64),
        "MISSING_OPTION": ("--file", label_path),
        "DOUBLE_FILE": (*original_args[1:], "--file", label_path),
        "DOUBLE_PIN": (*original_args[1:], "--sha256", digest(first)),
        "DIRECTORY": ("--file", files_dir, "--sha256", digest(first)),
        "MISSING_FILE": ("--file", files_dir / "missing.txt", "--sha256", digest(first)),
    }.items():
        reject(invoke(launcher, cwd, "task-intent-prepare", *args), label)
        labels.append(label)
    need(not list(cwd.iterdir()) and all(path.read_bytes() == raw for path, raw in paths.items())
         and digest(baseline.read_bytes()) == PIN, "OBSERVED_SCOPE_UNCHANGED")
    print(json.dumps(dict(status=PASS, baseline=BASE, baseline_installed_and_verb_absent=True,
                          structured_source_sha256=digest(first), verbatim_source_sha256=digest(second),
                          updated_source_sha256=digest(modified), request_sha256=[a, b, c],
                          independent_public_synthetic_documents=2, accepted_input_revisions=3,
                          clarification_cases=["ambiguity", "conflict", "literal_opposites"],
                          held=labels, input_and_caller_unchanged=True, origin="UNVERIFIED",
                          os_wide_telemetry=False, **FALSE), sort_keys=True))


if __name__ == "__main__":
    main(*map(lambda value: Path(value).resolve(), sys.argv[1:]))
