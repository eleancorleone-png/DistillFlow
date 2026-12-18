"""Actual installed red/green for selected local task revision review."""
import base64
import hashlib
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
HELPERS = runpy.run_path(str(HERE / "check_personal_cloud_selected_task_text_056.py"))
invoke = HELPERS["invoke"]
BASE = "784b00bba95d66c7ca958c56e2aa10d43984b0a2"
PIN = "3b7ac40cb7b3938387a26dd0645c92a6e0d23526505df724ad9342d60f6095df"
PASS = "INSTALLED_TASK_INTENT_CHANGE_REVIEW_PASS_057"
FLAGS = dict(dispatch=False, release=False, execution_eligible=False, formal_acceptance=False)
VERB = "task-intent-review"


def need(condition, category):
    if not condition:
        raise RuntimeError("TEXT_057_" + category)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def one(run, code, label):
    need(run.returncode == code and not run.stderr and len(run.stdout.splitlines()) == 1,
         label + "_EXIT")
    return json.loads(run.stdout)


def occurrences(raw, part):
    positions = []
    end = 0
    while (start := raw.find(part, end)) >= 0:
        end = start + len(part)
        positions.append([start, end])
    return positions


def verify(installed, scratch, old_archive, installer):
    area = scratch / "review-057"
    area.mkdir(mode=0o700)
    inputs = area / "data"
    cwd = area / "caller"
    old_area = area / "old"
    for path in (inputs, cwd, old_area):
        path.mkdir(mode=0o700)
    need(digest(old_archive.read_bytes()) == PIN, "BASELINE_PIN")
    need(one(invoke(installer, cwd, "init-workspace", old_area,
                    installer_profile=True), 0, "OLD_INIT") ==
         {"status": "WORKSPACE_READY"}, "OLD_INIT")
    receipt = one(invoke(installer, cwd, "install", old_archive, "--sha256", PIN,
                         "--workspace", old_area, installer_profile=True), 0, "OLD_INSTALL")
    label = "distillflow-personal-cloud@0.48.0"
    need(receipt.get("status") == "FILES_INSTALLED_NOT_EXECUTED" and
         receipt.get("workspace_relative_path") == label and receipt.get("sha256") == PIN,
         "OLD_RECEIPT")
    old = old_area / label
    provenance = json.loads((old / "SOURCE-PROVENANCE.json").read_bytes())
    need(provenance["candidate_commit"] == BASE, "OLD_PROVENANCE")
    old_launch = old / "preview" / "launch.py"
    launch = installed / "preview" / "launch.py"
    need(one(invoke(old_launch, cwd, "doctor"), 0, "OLD_DOCTOR") ==
         {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
         "OLD_DOCTOR")
    written = {}

    def save(name, raw):
        target = inputs / (name + ".txt")
        target.write_bytes(raw)
        written[target] = raw
        return target

    original = ("Goal: 审阅清单\r\nRequirement: Keep original CSV\r\n"
                "Requirement: Do include rows\r\nRequirement: Set retry=2\r\n"
                "Requirement: Set retry=2\r\nRequirement: Use /exports/daily\r\n"
                "Inference: Prefer 30 ms\r\n").encode()
    revised = ("Goal: 审阅清单\nRequirement: Set retry=2\n"
               "Requirement: Keep original CSV\nRequirement: Do not include rows\n"
               "Suggestion: Use /exports/daily\nInference: Prefer 50 ms\n").encode()
    source, revision = save("original", original), save("revised", revised)
    generated = invoke(old_launch, cwd, "task-intent-prepare", "--file", source,
                       "--sha256", digest(original))
    marker = one(generated, 0, "OLD_REAL_056")
    need(marker.get("status") == "UNSENT" and marker.get("representation") == "structured" and
         marker.get("selected_sha256") == digest(original) and generated.stdout.endswith(b"\n"),
         "OLD_REAL_056")
    packet = save("real-old-056-stdout", generated.stdout)

    def args(pack=packet, base=source, rev=revision):
        args = []
        for flag, p in (("--baseline-packet", pack), ("--baseline-source", base),
                        ("--revised-source", rev)):
            args += [flag, p, flag + "-sha256", digest(written[p])]
        return args

    def review(*values):
        return invoke(launch, cwd, VERB, *values)

    def success(values, *, changes, bytes_change):
        row = one(review(*values), 0, "REVIEW")
        need(set(row) == set(FLAGS) | {"status", "origin", "inputs", "source_bytes_changed",
                                      "projected_content_changed", "requirements", "literals"} and
             all(row[k] is False for k in FLAGS) and row["status"] == "INTENT_CHANGE_REVIEW" and
             row["origin"] == "UNVERIFIED" and row["projected_content_changed"] is changes and
             row["source_bytes_changed"] is bytes_change, "REVIEW_ENVELOPE")
        expect = {str(values[i])[2:].replace("-", "_"): values[i + 1] for i in (2, 6, 10)}
        need(row["inputs"] == expect, "REVIEW_PINS")
        return row

    def reject(values, label, status="HOLD", precise=None):
        row = one(review(*values), 2, label)
        extra = {} if precise is None else precise
        if status == "HOLD":
            extra = {"reason": "TASK_INTENT_REVIEW_UNAVAILABLE"}
        need(row == {"status": status, **FLAGS, **extra}, label + "_REDACTED")

    unavailable = invoke(old_launch, cwd, VERB, *args())
    need(unavailable.returncode == 2 and not unavailable.stdout and
         b"invalid choice" in unavailable.stderr, "OLD_REVIEW_NOT_PRESENT")
    row = success(args(), changes=True, bytes_change=True)
    requirements = {}
    for item in row["requirements"]:
        need(set(item) == {"text", "change", "baseline_ranges", "revised_ranges"}
             and item["text"] not in requirements, "REQUIREMENT_SHAPE")
        requirements[item["text"]] = item
    wanted = {
        "Keep original CSV": ("retained", occurrences(original, b"Keep original CSV"), occurrences(revised, b"Keep original CSV")),
        "Do include rows": ("removed", occurrences(original, b"Do include rows"), []),
        "Do not include rows": ("added", [], occurrences(revised, b"Do not include rows")),
        "Set retry=2": ("count_changed", occurrences(original, b"Set retry=2"), occurrences(revised, b"Set retry=2")),
        "Use /exports/daily": ("removed", occurrences(original, b"Use /exports/daily"), []),
    }
    need(set(requirements) == set(wanted), "REQUIREMENT_MEMBERSHIP")
    for value, (change, refs_old, refs_new) in wanted.items():
        need(requirements[value] == dict(text=value, change=change, baseline_ranges=refs_old,
                                         revised_ranges=refs_new), "REQUIREMENT_RANGES")
    literals = {}
    for item in row["literals"]:
        need(set(item) == {"kind", "bytes_b64", "role", "change", "baseline_ranges",
                          "revised_ranges"}, "LITERAL_SHAPE")
        raw = base64.b64decode(item["bytes_b64"], validate=True)
        key = (item["kind"], raw, item["role"])
        need(key not in literals, "LITERAL_ROWS_UNIQUE")
        literals[key] = (item["change"], item["baseline_ranges"], item["revised_ranges"])
    expected = {
        ("formula", b"retry=2", "confirmed"): ("count_changed", occurrences(original, b"retry=2"), occurrences(revised, b"retry=2")),
        ("path", b"/exports/daily", "confirmed"): ("removed", occurrences(original, b"/exports/daily"), []),
        ("path", b"/exports/daily", "suggested"): ("added", [], occurrences(revised, b"/exports/daily")),
        ("number", b"30 ms", "inferred"): ("removed", occurrences(original, b"30 ms"), []),
        ("number", b"50 ms", "inferred"): ("added", [], occurrences(revised, b"50 ms")),
    }
    need(literals == expected, "LITERAL_VALUE_ROLE_RANGE")
    reformatted = save("same-projection", original.replace(b"\r\n", b"\n"))
    no_change = success(args(rev=source), changes=False, bytes_change=False)
    moved = success(args(rev=reformatted), changes=False, bytes_change=True)
    for check in (no_change, moved):
        need(all(it["change"] == "retained"
                 for it in check["requirements"] + check["literals"]), "NO_FALSE_CHANGE")

    opaque = save("opaque", b"Please compare the stockroom headers.\n")
    reject(args(rev=opaque), "OPAQUE", status="UNSUPPORTED_COMPARISON")
    mixed = save("mixed", b"Goal: Inspect\nUnlabelled line\nConflict: Which fact is correct?\n")
    reject(args(rev=mixed), "MIXED")
    word = b"Which column should change?"
    unresolved = b"Goal: Inspect\nAmbiguity: " + word + b"\n"
    reject(args(rev=save("ambiguous", unresolved)), "CLARIFY", status="CLARIFY",
           precise=dict(reason="CONFLICTING_OR_UNSPECIFIED_INTENT",
                        clarification_ranges=occurrences(unresolved, word)))
    conflict = b"Goal: Inspect\nConflict: " + word + b"\n"
    reject(args(rev=save("conflicted", conflict)), "CONFLICT", status="CLARIFY",
           precise=dict(reason="CONFLICTING_OR_UNSPECIFIED_INTENT",
                        clarification_ranges=occurrences(conflict, word)))
    end = b"\r\n" if generated.stdout.endswith(b"\r\n") else b"\n"
    wrong = json.loads(generated.stdout)
    packet_input = wrong["instruction_request"]
    inner = json.loads(base64.b64decode(packet_input["original_b64"], validate=True))
    target = next(record for record in inner["records"] if record["role"] == "confirmed")
    target["role"] = "suggested"
    forged_payload = json.dumps(inner, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=False).encode()
    packet_input.update(original_b64=base64.b64encode(forged_payload).decode(), sha256=digest(forged_payload))
    forged = json.dumps(wrong, sort_keys=True, separators=(",", ":"),
                        ensure_ascii=False).encode() + end
    reject(args(pack=save("fresh-pin-forged-role", forged)), "FORGED_ROLE")
    altered = json.loads(generated.stdout)
    nested = altered["instruction_request"]
    mutated = json.loads(base64.b64decode(nested["original_b64"], validate=True))
    mutated["protected_spans"][0]["start"] += 1
    payload = json.dumps(mutated, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    nested.update(original_b64=base64.b64encode(payload).decode(), sha256=digest(payload))
    changed_coordinates = json.dumps(altered, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode() + end
    reject(args(pack=save("fresh-pin-forged-coordinates", changed_coordinates)), "FORGED_COORDINATES")
    other_eol = b"\n" if end == b"\r\n" else b"\r\n"
    alternate = generated.stdout[:-len(end)] + other_eol
    alternate_row = success(args(pack=save("alternate-terminal-newline", alternate)),
                            changes=True, bytes_change=True)
    alternate_row["inputs"]["baseline_packet_sha256"] = digest(generated.stdout)
    need(alternate_row == row, "COMPATIBLE_TERMINAL_NEWLINE")
    reject(args(pack=save("extra-packet-line", generated.stdout + b"{}\n")), "TRANSCRIPT")
    reject(args(base=revision), "MISMATCHED_SOURCE")
    stale = args()
    stale[3] = "0" * 64
    reject(stale, "STALE_PIN")
    reject(args() + list(args()[:2]), "DUPLICATE_FLAG")
    reject(args()[:-2], "MISSING_FLAG")
    reordered = args()[8:] + args()[:4] + args()[4:8]
    good = one(review(*reordered), 0, "REORDERED")
    need(good == row, "REORDERED_IDENTICAL")
    output_identity = digest(json.dumps(row, sort_keys=True, separators=(",", ":"),
                                        ensure_ascii=False).encode())
    # The native packet final newline differs by OS; normalize only that input
    # pin for the separately reported cross-platform diff fingerprint.
    cross = {**row, "inputs": {**row["inputs"], "baseline_packet_sha256": digest(generated.stdout.rstrip(b"\r\n"))}}
    cross_digest = digest(json.dumps(cross, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode())
    need(not list(cwd.iterdir()) and all(path.read_bytes() == data for path, data in written.items())
         and digest(old_archive.read_bytes()) == PIN, "OBSERVED_FILES_UNCHANGED")
    print(json.dumps(dict(status=PASS, old_installed_commit=BASE, old_review_verb_absent=True,
                          genuine_raw_056_baseline=True, unchanged_input_and_caller=True,
                          product_review_sha256=output_identity, cross_host_review_sha256=cross_digest,
                          count_changes=True, role_changes=True, line_shift_is_not_content_change=True,
                          comparison_rejections=11, os_wide_telemetry=False, **FLAGS), sort_keys=True))


if __name__ == "__main__":
    verify(*map(lambda opt: Path(opt).resolve(), sys.argv[1:]))
