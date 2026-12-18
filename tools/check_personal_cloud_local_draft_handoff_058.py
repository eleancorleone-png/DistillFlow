"""Installed 058 raw local continuity witness. Reports only counts and digests."""
import base64
import json
from pathlib import Path
import runpy
import sys

H = runpy.run_path(str(Path(__file__).with_name("check_personal_cloud_task_intent_review_057.py")))
invoke, digest, occurrences, FLAGS = (H[k] for k in ("invoke", "digest", "occurrences", "FLAGS"))
BASE = "1b407df154befd706499acc8ff149ec5497116b3"
PIN = "7a5f1f74ffd179886ab69dfd6836973ab30916f7c26ca6d0b74272d878e3a672"
PASS = "INSTALLED_LOCAL_DRAFT_HANDOFF_PASS_058"


def need(value, tag):
    if not value:
        raise RuntimeError("DRAFT_058_" + tag)


def json_line(run, code, tag):
    need(run.returncode == code and not run.stderr and len(run.stdout.splitlines()) == 1, tag)
    return json.loads(run.stdout)


def wire(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def verify(installed, scratch, archive, installer):
    area = scratch / "draft-058"
    cwd, inputs, old_home = (area / x for x in ("caller", "input", "old"))
    area.mkdir(mode=0o700)
    for path in (cwd, inputs, old_home):
        path.mkdir(mode=0o700)
    need(digest(archive.read_bytes()) == PIN, "OLD_PIN")
    need(json_line(invoke(installer, cwd, "init-workspace", old_home, installer_profile=True),
                   0, "OLD_INIT") == {"status": "WORKSPACE_READY"}, "OLD_INIT")
    receipt = json_line(invoke(installer, cwd, "install", archive, "--sha256", PIN, "--workspace",
                              old_home, installer_profile=True), 0, "OLD_INSTALL")
    label = "distillflow-personal-cloud@0.49.0"
    need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED" and
         receipt["workspace_relative_path"] == label and receipt["sha256"] == PIN, "OLD_RECEIPT")
    old = old_home / label
    need(json.loads((old / "SOURCE-PROVENANCE.json").read_bytes())["candidate_commit"] == BASE,
         "OLD_PROVENANCE")
    old_launcher = old / "preview" / "launch.py"
    launch = installed / "preview" / "launch.py"
    need(json_line(invoke(old_launcher, cwd, "doctor"), 0, "OLD_DOCTOR") ==
         {"status": "INSTALLED_SOURCE_CONSISTENT", "scope": "INSTALLED_SOURCE_RECORD_ONLY"},
         "OLD_DOCTOR")
    written = {}

    def save(name, data):
        path = inputs / (name + ".txt")
        path.write_bytes(data)
        written[path] = data
        return path

    def options(*pairs):
        return [v for flag, path in pairs for v in (flag, path, ("--sha256" if flag == "--file" else flag + "-sha256"), digest(written[path]))]

    def compare(*args):
        return invoke(launch, cwd, "task-intent-review", *args)

    def refusal(args, tag, status="HOLD", ranges=None):
        got = json_line(compare(*args), 2, tag)
        extra = ({"reason": "TASK_INTENT_REVIEW_UNAVAILABLE"} if status == "HOLD" else
                 {"reason": "CONFLICTING_OR_UNSPECIFIED_INTENT", "clarification_ranges": ranges}
                 if status == "CLARIFY" else {})
        need(got == {"status": status, **FLAGS, **extra}, tag + "_REDACTED")

    normalized = []
    for i, (goal, keep, fresh, literal) in enumerate((
            ("校对门牌", "Do retain signs", "Do not retain signs", "/labels/north"),
            ("Review stage lighting", "Keep both spotlights", "Keep one spotlight", "/lighting/rig"))):
        before = f"Goal: {goal}\r\nRequirement: {keep}\r\nRequirement: Use {literal}\r\n".encode()
        after = f"Goal: {goal}\nRequirement: {fresh}\nSuggestion: Use {literal}\n".encode()
        original, revision = save(f"source-{i}", before), save(f"revision-{i}", after)
        old_prepare_args = options(("--file", original))
        prior = invoke(old_launcher, cwd, "task-intent-prepare", *old_prepare_args)
        prior_doc = json_line(prior, 0, "REAL_OLD_PREPARE")
        need(prior_doc["status"] == "UNSENT" and prior_doc["representation"] == "structured" and
             prior_doc["selected_sha256"] == digest(before), "REAL_OLD_PREPARE")
        packet = save(f"old-stdout-{i}", prior.stdout)
        old_opts = options(("--baseline-packet", packet), ("--baseline-source", original),
                           ("--revised-source", revision))
        old_diff = json_line(invoke(old_launcher, cwd, "task-intent-review", *old_opts), 0, "OLD_DIFF")
        raw = invoke(launch, cwd, "task-intent-prepare", *old_prepare_args, "--retain-draft")
        capsule = json_line(raw, 0, "REAL_RETAIN")
        need(capsule == dict(schema="DF-LOCAL-DRAFT/1", source_b64=base64.b64encode(before).decode(),
                             source_sha256=digest(before),
                             prepared_sha256=digest(prior.stdout.rstrip(b"\r\n"))), "CAPSULE_MINIMAL")
        artifact = save(f"capsule-{i}", raw.stdout)
        obsolete = invoke(old_launcher, cwd, "task-intent-prepare", *old_prepare_args, "--retain-draft")
        need(json_line(obsolete, 2, "OLD_RETAIN_ABSENT") ==
             dict(FLAGS, status="HOLD", reason="TASK_INTENT_UNAVAILABLE"), "OLD_RETAIN_ABSENT")
        retired = inputs / f"retired-{i}.txt"
        original.rename(retired)
        del written[original]
        written[retired] = before
        need(not original.exists(), "SOURCE_MOVED")
        old_refusal = json_line(invoke(old_launcher, cwd, "task-intent-review", *old_opts),
                                2, "OLD_SOURCE_REQUIRED")
        need(old_refusal == dict(FLAGS, status="HOLD", reason="TASK_INTENT_REVIEW_UNAVAILABLE"),
             "OLD_SOURCE_REQUIRED")
        current = options(("--draft-capsule", artifact), ("--revised-source", revision))

        def verify_review(run, selected, baseline, expected):
            row = json_line(run, 0, "FRESH_REVIEW")
            need(set(row) == set(old_diff) | {"historical"} and
                 row["inputs"] == dict(draft_capsule_sha256=digest(selected), baseline_source_sha256=digest(baseline),
                                       revised_source_sha256=digest(after)) and
                 row["historical"] == dict(state="LOCAL_DRAFT_PREPARED_UNSENT", current_state="UNKNOWN",
                                           pending="UNKNOWN") and row["origin"] == "UNVERIFIED" and
                 all(row[k] is False for k in FLAGS), "UNVERIFIED_FRESH_REVIEW")
            compared = {k: v for k, v in row.items() if k not in {"inputs", "historical"}}
            if expected:
                need(compared == {k: v for k, v in old_diff.items() if k != "inputs"}, "SAME_DIFF_CORE")
            return row

        row = verify_review(compare(*current), raw.stdout, before, True)
        req = {x["text"]: x for x in row["requirements"]}
        need(req[keep]["change"] == "removed" and req[keep]["baseline_ranges"] == occurrences(before, keep.encode())
             and req[fresh]["change"] == "added" and req[fresh]["revised_ranges"] == occurrences(after, fresh.encode())
             and {(x["role"], x["change"]) for x in row["literals"]
                  if base64.b64decode(x["bytes_b64"]) == literal.encode()} ==
                 {("confirmed", "removed"), ("suggested", "added")}, "INDEPENDENT_RANGES")
        normalized.append(digest(wire({k: v for k, v in row.items() if k != "inputs"})))
        if i:
            continue

        def case(tag, data):
            return options(("--draft-capsule", save(tag, data)), ("--revised-source", revision))

        altered = before.replace(keep.encode(), b"Keep alternate signs")
        changed = dict(capsule, source_b64=base64.b64encode(altered).decode())
        refusal(case("wrong-inner-source", wire(changed) + b"\n"), "WRONG_INNER_SOURCE")
        changed["source_sha256"] = digest(altered)
        refusal(case("wrong-inner-prepared", wire(changed) + b"\n"), "WRONG_INNER_PREPARED")
        refusal(case("extra-authority", wire(dict(capsule, approved=True, completed=True)) + b"\n"), "EXTRA_AUTHORITY")
        refusal(case("duplicate-key", wire(capsule)[:-1] + b',"schema":"DF-LOCAL-DRAFT/1"}\n'), "DUPLICATE_KEY")
        refusal(case("truncated", wire(capsule)[:-1] + b"\n"), "TRUNCATED")
        refusal(case("oversize", b"x" * 100000), "OVERSIZE")
        stale = current.copy()
        stale[3] = "0" * 64
        refusal(stale, "OUTER_PIN")
        refusal(current + current[:4], "DUPLICATE_PIN")
        refusal(current + old_opts[:4], "MIXED")
        refusal(current[:-4], "MISSING")
        verbatim = save("verbatim", b"Review notes without a strict grammar.\n")
        refusal(options(("--draft-capsule", artifact), ("--revised-source", verbatim)),
                "VERBATIM", "UNSUPPORTED_COMPARISON")
        ambiguity = b"Goal: Inspect\nConflict: Which header?\n"
        conflict = save("conflict", ambiguity)
        refusal(options(("--draft-capsule", artifact), ("--revised-source", conflict)),
                "CLARIFY", "CLARIFY", occurrences(ambiguity, b"Which header?"))
        link = inputs / "linked.txt"
        import os
        os.link(artifact, link)
        refusal(["--draft-capsule", link, "--draft-capsule-sha256", digest(raw.stdout), *current[4:]], "HARDLINK")
        link.unlink()
        # A materially edited, internally consistent capsule is not authenticated.
        looked = save("lookalike-draft", altered)
        compiled = invoke(launch, cwd, "task-intent-prepare", *options(("--file", looked)))
        need(json_line(compiled, 0, "LOOKALIKE_PREPARE")["status"] == "UNSENT", "LOOKALIKE_PREPARE")
        changed["prepared_sha256"] = digest(compiled.stdout.rstrip(b"\r\n"))
        imitation = wire(changed) + b"\n"
        verify_review(compare(*case("lookalike", imitation)), imitation, altered, False)
    need(not list(cwd.iterdir()) and all(p.read_bytes() == b for p, b in written.items())
         and digest(archive.read_bytes()) == PIN, "FILES_UNCHANGED")
    print(json.dumps(dict(status=PASS, baseline=BASE, real_handoffs=2, old_review_and_absent_path_checked=True,
                          producer_exited=True, matching_review_digests=normalized, held_or_clarified=13,
                          lookalike_unverified=True, observed_inputs_unchanged=True, os_wide_telemetry=False,
                          **FLAGS), sort_keys=True))


def check_relay_guard(ref):
    """Evaluate the exact checked-in relay predicates for the exact scoped ref."""
    import re

    root = Path(__file__).resolve().parent.parent
    workflow = (root / ".github" / "workflows" / "v1-cloud-integration.yml").read_text(encoding="utf-8")
    ps = (root / "tools" / "test_personal_cloud_standard_user.ps1").read_text(encoding="utf-8")
    need(ref in ("refs/heads/work/w09-installed-local-draft-handoff-058",
                 "refs/heads/work/w11-installed-selected-integer-data-review-059",
                 "refs/heads/work/w06-w14-installed-explicit-local-reference-input-060",
                 "refs/heads/work/w11-w14-installed-integer-proposal-review-061",
                 "refs/heads/work/w12-w14-installed-integer-proposal-workbench-062",
                 "refs/heads/work/w06-w09-installed-use-reviewed-draft-063",
                 "refs/heads/work/w13-w14-installed-pinned-result-keep-064",
                 "refs/heads/work/w11-w14-installed-fixture-occurrence-readback-065",
                 "refs/heads/work/w08-installed-published-context-delivery-binding-066",
                 "refs/heads/work/w09-installed-attempt-outcome-boundary-067",
                 "refs/heads/work/w10-installed-reference-delivery-expiry-068",
                 "refs/heads/work/w12-installed-pinned-result-view-069",
                 "refs/heads/work/w06-installed-review-goal-change-070",
                 "refs/heads/work/w10-w12-installed-research-unsent-preview-071",
                 "refs/heads/work/w11-installed-pinned-integer-pilot-074",
                 "refs/heads/work/w12-first-task-explicit-result-keep-072",
                 "refs/heads/work/w06-w12-installed-selected-task-preview-075"), "RELAY_UNEXPECTED_REF")
    repo = "eleancorleone-png/DistillFlow"

    def section(name):
        return re.search(r"\n  " + name + r":\n([\s\S]+?)(?=\n  [a-z][a-z-]+:\n|\Z)", workflow)[1]

    def condition(body, indent):
        return re.search(r"(?m)^" + " " * indent + r"if: ([^\n]+)$", body)[1]

    def evaluate(expression, values):
        def fold(m):
            key, op, s, word = m.groups()
            target = s if s is not None else word == "true"
            equal = values[key] == target
            return str(equal if op == "==" else not equal)

        expression = re.sub(r"(github\.[a-z.]+) (==|!=) (?:'([^']*)'|(true|false))", fold, expression)
        expression = expression.replace("&&", " and ").replace("||", " or ")
        need(re.fullmatch(r"(?:\s|[()]|True|False|and|or)+", expression), "RELAY_UNSUPPORTED_PREDICATE")
        return eval(expression, {"__builtins__": {}}, {})

    windows, consumer = section("windows-package"), section("linux-result-read")
    browser = windows.split("        id: browser\n", 1)[1].split("\n      - ", 1)[0]
    relay = re.search(r"(?m)^\$resultPanel = (.*)$", ps)[1]
    array = re.search(r"-cin @\(([^)]*)\)", relay)[1]
    allow = re.findall(r"'([^']+)'", array)
    need(relay.startswith("$prebuilt -or ($WorkspacePreview -and $env:GITHUB_REF -cin @(")
         and ref in allow and "if ($resultPanel -and !$holding) {" in ps
         and "$env:GITHUB_OUTPUT" in ps[ps.index("if ($resultPanel -and !$holding) {"):],
         "WINDOWS_RELAY_SCOPE")
    for actual_repo, private, visibility, expected in (
            (repo, False, "public", True), (repo, True, "private", False),
            ("other/DistillFlow", False, "public", False), (repo, False, "internal", False)):
        values = {"github.ref": ref, "github.repository": actual_repo,
                  "github.event.repository.private": private, "github.event.repository.visibility": visibility}
        sender = evaluate(condition(windows, 4), values) and evaluate(condition(browser, 8), values)
        need(sender is expected and evaluate(condition(consumer, 4), values) is expected, "RELAY_TRUTH")
    for key in ("b64", "sha"):
        need("result_" + key + ": " + "$" + "{{ steps.browser.outputs.result_" + key + " }}" in windows
             and "$" + "{{ needs.windows-package.outputs.result_" + key + " }}" in consumer,
             "RELAY_OUTPUTS")
    dependencies = re.search(r"(?m)^    needs: \[([^]]+)\]$", consumer)[1]
    need(set(p.strip() for p in dependencies.split(",")) == {"linux-package", "windows-package"},
         "RELAY_DEPENDENCIES")
    print("DRAFT_058_RELAY_BRANCH_CONTRACT_PASS")


if __name__ == "__main__":
    if len(sys.argv) in (2, 3) and sys.argv[1] == "--check-relay-guard":
        check_relay_guard(sys.argv[2] if len(sys.argv) == 3 else
                          "refs/heads/work/w09-installed-local-draft-handoff-058")
    else:
        verify(*map(lambda opt: Path(opt).resolve(), sys.argv[1:]))
