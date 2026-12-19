"""Actual same-install Windows/non-root Linux PIPE revision witness for 085."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

SAFETY = dict(dispatch=False, release=False, execution_eligible=False, formal_acceptance=False)
HOLD = dict(SAFETY, status="HOLD", reason="TASK_INTENT_REVIEW_UNAVAILABLE")
UNSUPPORTED = dict(SAFETY, status="UNSUPPORTED_COMPARISON")
TYPED = ("goal_change", "requirements", "literals", "source_bytes_changed",
         "projected_content_changed")


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def snapshot(root):
    return {p.relative_to(root).as_posix(): None if p.is_dir() else digest(p.read_bytes())
            for p in root.rglob("*")}


def selection(role, path, pin=None):
    return ["--" + role, str(path), "--" + role + "-sha256",
            digest(path.read_bytes()) if pin is None else pin]


def packet(run, code, label):
    require(run.returncode == code and not run.stderr, f"{label}: exit/stderr")
    require(0 < len(run.stdout) <= 96 * 1024 and len(run.stdout.splitlines()) == 1,
            f"{label}: one bounded line")
    result = json.loads(run.stdout)
    require(type(result) is dict and all(result.get(k) is v for k, v in SAFETY.items()),
            f"{label}: safety")
    return result


def main():
    require(len(sys.argv) == 3, "expected INSTALLED_ROOT SCRATCH_PARENT")
    install = Path(sys.argv[1]).resolve(strict=True)
    scratch = Path(sys.argv[2]).resolve(strict=True)
    launch = install / "preview" / "launch.py"
    require(launch.is_file(), "installed launcher unavailable")
    if os.name == "nt":
        require(ctypes.windll.shell32.IsUserAnAdmin() == 0,
                "witness requires ordinary Windows user")
        platform = "windows"
    elif sys.platform == "linux":
        require(os.geteuid() != 0, "witness requires non-root Linux user")
        platform = "linux"
    else:
        raise AssertionError("unsupported witness OS")
    require(scratch != install and install not in scratch.parents,
            "scratch must be outside installation")
    before_install = snapshot(install)
    original = "Goal: Inspect café stock 17.\nRequirement: Keep label Å.\nRequirement: Remove ticket 44.\n".encode("utf-8")
    revised = "Goal: Inspect 茶 stock 18.\nRequirement: Keep label Å.\nRequirement: Add ticket 52.\n".encode("utf-8")
    other = "Goal: 核对样例票据。\r\nRequirement: Retain label ß.\r\n".encode("utf-8")
    clarify = b"Goal: Reconcile two synthetic labels.\nAmbiguity: Which label is current?\n"
    verbatim = "Synthetic free form café paragraph without a role marker.\n".encode("utf-8")
    checked = []

    with tempfile.TemporaryDirectory(prefix="df085-", dir=scratch) as temp:
        root = Path(temp).resolve()
        managed = root / "managed"
        managed.mkdir()
        (managed / ".distillflow").mkdir()
        guarded = managed / "matching.txt"
        guarded.write_bytes(original)

        def put(name, raw):
            path = root / name
            path.write_bytes(raw)
            return path

        def run(command, args, raw=None):
            kw = {"stdin": subprocess.DEVNULL} if raw is None else {"input": raw}
            cmd = [sys.executable, "-I", "-B", "-S", str(launch), command, *args]
            return subprocess.run(cmd, cwd=managed, capture_output=True, timeout=20, **kw)

        def review(args):
            return run("task-intent-review", args)

        def produce_pipe(raw):
            actual = run("task-intent-prepare", ["--stdin"], raw)
            doc = packet(actual, 0, "actual installed PIPE")
            require(doc.get("schema") == "DF.W06.TASK.INTENT.PIPE/1"
                    and doc.get("source_kind") == "EXPLICIT_STDIN_PIPE"
                    and doc.get("status") == "UNSENT"
                    and doc.get("observed_sha256") == digest(raw)
                    and doc.get("independent_pin") == "NOT_PROVIDED"
                    and doc.get("origin") == "UNVERIFIED"
                    and "selected_sha256" not in doc
                    and actual.stdout.endswith(b"\n") and not actual.stdout.endswith(b"\r\n"),
                    "real unverified PIPE/1 framing")
            return actual.stdout

        orig_file = put("original.txt", original)
        rev_file = put("revision.txt", revised)
        other_file = put("other.txt", other)
        clarify_file = put("clarify.txt", clarify)
        verb_file = put("verbatim.txt", verbatim)
        pipe_raw, other_raw = produce_pipe(original), produce_pipe(other)
        require(pipe_raw != other_raw, "distinct authored PIPE outputs")
        pipe_file = put("actual-pipe.json", pipe_raw)
        other_pipe = put("other-pipe.json", other_raw)
        identical = put("identical-copy.json", pipe_raw)
        verb_pipe = put("verbatim-pipe.json", produce_pipe(verbatim))
        require(json.loads(verb_pipe.read_bytes()).get("representation") == "verbatim",
                "non-structured actual PIPE test setup")
        altered = put("altered-pipe.json", b" " + pipe_raw)
        changed_doc = json.loads(pipe_raw)
        changed_doc["observed_sha256"] = digest(other)
        changed_doc_path = put("altered-observed.json",
                               json.dumps(changed_doc, sort_keys=True, separators=(",", ":"),
                                          ensure_ascii=False).encode("utf-8") + b"\n")
        crlf = put("altered-crlf.json", pipe_raw[:-1] + b"\r\n")
        by_file = run("task-intent-prepare", selection("file", orig_file)[:2] +
                      ["--sha256", digest(original)])
        require(packet(by_file, 0, "057 native FILE baseline")["status"] == "UNSENT",
                "native FILE status")
        file_packet = put("file-packet.json", by_file.stdout)
        old = selection("baseline-packet", file_packet)
        new = selection("pipe-baseline", pipe_file)
        base = selection("baseline-source", orig_file)
        rev = selection("revised-source", rev_file)
        args = new + base + rev
        before = snapshot(root)

        legacy = packet(review(old + base + rev), 0, "same-installed 057/070 oracle")
        actual = review(args)
        got = packet(actual, 0, "same-installed PIPE revision")
        require(legacy["status"] == got["status"] == "INTENT_CHANGE_REVIEW"
                and all(got.get(k) == legacy.get(k) for k in TYPED)
                and got["source_bytes_changed"] and got["projected_content_changed"]
                and bool(got["literals"]), "typed old/new parity")
        require(got.get("inputs") == dict(pipe_baseline_sha256=digest(pipe_raw),
                                         baseline_source_sha256=digest(original),
                                         revised_source_sha256=digest(revised))
                and got.get("origin") == "UNVERIFIED"
                and all(got.get("preparation", {}).get(k) == v for k, v in
                        dict(origin="UNVERIFIED", independent_pin="NOT_PROVIDED").items())
                and "instruction_request" not in got, "review pins separate from provenance")
        for side, data, text in (("before", original, "Inspect café stock 17."),
                                 ("after", revised, "Inspect 茶 stock 18.")):
            raw = text.encode("utf-8")
            start = data.index(raw)
            require(got["goal_change"][side] == dict(text=text, range=[start, start + len(raw)]),
                    "independent UTF-8 goal range")
        rows = {row["text"]: row for row in got["requirements"]}
        for text, change in (("Keep label Å.", "retained"), ("Remove ticket 44.", "removed"),
                             ("Add ticket 52.", "added")):
            row = rows[text]
            require(row["change"] == change, "expected requirement change")
            raw = text.encode("utf-8")
            for field, data in (("baseline_ranges", original), ("revised_ranges", revised)):
                start = data.find(raw)
                require(row[field] == ([] if start < 0 else [[start, start + len(raw)]]),
                        "independent UTF-8 requirement range")
        identical_run = review(selection("pipe-baseline", identical) + base + rev)
        require(identical_run.returncode == 0 and not identical_run.stderr
                and identical_run.stdout == actual.stdout, "same bytes lawful rename")
        other_review = review(selection("pipe-baseline", other_pipe) +
                              selection("baseline-source", other_file) + rev)
        require(packet(other_review, 0, "second authentic PIPE review")["status"]
                == "INTENT_CHANGE_REVIEW", "second authored review")
        review_pin = digest(actual.stdout)
        # Refusal through the old adopter is tested with genuine PIPE bytes in
        # the draft role; no historical artifact or old candidate is required.
        for label, options in (
            ("old packet lane rejects PIPE", selection("baseline-packet", pipe_file) + base + rev),
            ("old capsule adopter rejects PIPE", selection("draft-capsule", pipe_file) + rev
             + ["--use-reviewed-sha256", review_pin]),
            ("no PIPE adoption", args + ["--use-reviewed-sha256", review_pin]),
            ("old review pin", args + ["--use-reviewed-sha256", digest(review(old + base + rev).stdout)]),
            ("different authentic PIPE", selection("pipe-baseline", other_pipe) + base + rev),
            ("wrong original", new + selection("baseline-source", other_file) + rev),
            ("wrong pipe pin", selection("pipe-baseline", pipe_file, digest(other_raw)) + base + rev),
            ("wrong original pin", new + selection("baseline-source", orig_file, digest(other)) + rev),
            ("wrong revision pin", new + base + selection("revised-source", rev_file, digest(original))),
            ("repinned changed JSON whitespace", selection("pipe-baseline", altered) + base + rev),
            ("repinned changed JSON field", selection("pipe-baseline", changed_doc_path) + base + rev),
            ("repinned CRLF", selection("pipe-baseline", crlf) + base + rev),
            ("managed original", new + selection("baseline-source", guarded) + rev),
            ("mixed baseline flags", args + old),
            ("omitted revision pin", args[:-2]),
        ):
            require(packet(review(options), 2, label) == HOLD, label + ": exact HOLD")
            checked.append(label)
        unsupported = review(selection("pipe-baseline", verb_pipe)
                             + selection("baseline-source", verb_file)
                             + selection("revised-source", root / "absent.txt", "0" * 64))
        require(packet(unsupported, 2, "verbatim baseline before missing revision") == UNSUPPORTED,
                "baseline must reject structured comparison before reading revision")
        clarified = packet(review(new + base + selection("revised-source", clarify_file)), 2,
                           "real revision clarification")
        require(clarified.get("status") == "CLARIFY" and clarified.get("clarification_ranges")
                and "instruction_request" not in clarified, "clarification without request")
        require(snapshot(root) == before and snapshot(install) == before_install,
                "review commands changed witness or install state")

    print(json.dumps(dict(status="INSTALLED_PIPE_DRAFT_REVISION_REVIEW_PASS_085",
                          platform=platform, ordinary_or_nonroot=True,
                          formal_acceptance=False, actual_pipe_sha256=[digest(pipe_raw), digest(other_raw)],
                          typed_byte_range_parity=True, refusals=checked,
                          installed_and_witness_state_unchanged=True), sort_keys=True))


if __name__ == "__main__":
    main()
