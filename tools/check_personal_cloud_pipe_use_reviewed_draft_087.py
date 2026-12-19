"""Native 087 witness; keep 085's unsupported adoption assertions on 085."""
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

def _load_085_helpers():
    path = Path(__file__).resolve().with_name("check_personal_cloud_pipe_revision_review_085.py")
    spec = importlib.util.spec_from_file_location("_df085_witness", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("missing fixed sibling 085 witness helpers")
    helpers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    return helpers


_helpers = _load_085_helpers()
HOLD, digest, packet = _helpers.HOLD, _helpers.digest, _helpers.packet
require, selection, snapshot = _helpers.require, _helpers.selection, _helpers.snapshot

USE = "--use-reviewed-sha256"


def main():
    require(len(sys.argv) == 4, "expected NEW_INSTALLED_ROOT OLD_085_INSTALLED_ROOT SCRATCH_PARENT")
    new, old, scratch = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
    require(new != old and new not in old.parents and old not in new.parents,
            "separate independent installations required")
    require(all(scratch != root and root not in scratch.parents for root in (new, old)),
            "scratch outside both installations")
    if os.name == "nt":
        require(ctypes.windll.shell32.IsUserAnAdmin() == 0, "ordinary Windows account required")
        platform = "windows"
    else:
        require(sys.platform == "linux" and os.geteuid() != 0, "non-root Linux required")
        platform = "linux"
    launches = [root / "preview" / "launch.py" for root in (new, old)]
    require(all(path.is_file() for path in launches), "both installed launchers needed")
    installs_before = [snapshot(root) for root in (new, old)]
    positives, refusals = [], []
    with tempfile.TemporaryDirectory(prefix="df087-", dir=scratch) as temp:
        root = Path(temp).resolve()
        cwd = root / "empty"
        cwd.mkdir()

        def run(launch, command, args, raw=None):
            stdin = {"stdin": subprocess.DEVNULL} if raw is None else {"input": raw}
            return subprocess.run(
                [sys.executable, "-I", "-B", "-S", str(launch), command, *args],
                cwd=cwd, capture_output=True, timeout=20, **stdin,
            )

        def review(args, index=0):
            return run(launches[index], "task-intent-review", args)

        def put(name, raw):
            path = root / name
            path.write_bytes(raw)
            return path

        def refuse(name, args, index=0):
            require(packet(review(args, index), 2, name) == HOLD, name + ": exact HOLD")
            refusals.append(name)

        cases = [
            ("Goal: Compare café labels 17.\nRequirement: Keep label Å.\n",
             "Goal: Compare 茶 labels 18.\nRequirement: Keep label Å.\nRequirement: Add lot 52.\n"),
            ("Goal: 核对发货记录。\r\nRequirement: Retain lot ß.\r\n",
             "Goal: 核对退货记录。\r\nRequirement: Retain lot ß.\r\nRequirement: Flag lot 21.\r\n"),
        ]
        pairs = []
        for i, (base_text, rev_text) in enumerate(cases):
            baseline, revision = base_text.encode("utf-8"), rev_text.encode("utf-8")
            piped = run(launches[0], "task-intent-prepare", ["--stdin"], baseline)
            pipe = packet(piped, 0, "real installed PIPE")
            require(pipe.get("schema") == "DF.W06.TASK.INTENT.PIPE/1"
                    and pipe.get("source_kind") == "EXPLICIT_STDIN_PIPE"
                    and pipe.get("status") == "UNSENT" and pipe.get("observed_sha256") == digest(baseline)
                    and pipe.get("origin") == "UNVERIFIED"
                    and pipe.get("independent_pin") == "NOT_PROVIDED", "actual PIPE contract")
            original = put(f"original-{i}.txt", baseline)
            revised = put(f"revision-{i}.txt", revision)
            pipe_file = put(f"actual-pipe-{i}.json", piped.stdout)
            pairs.append((pipe_file, original, revised))
        require(pairs[0][0].read_bytes() != pairs[1][0].read_bytes(), "distinct true PIPE responses")
        changed = put("changed.txt", b"Goal: Compare altered labels.\nRequirement: Flag lot 53.\n")
        reline = put("line-endings.txt", pairs[0][2].read_bytes().replace(b"\n", b"\r\n"))
        clarify = put("clarify.txt", b"Goal: Compare labels.\nAmbiguity: Which label is current?\n")
        scratch_before = snapshot(root)

        def roles(pipe, original, revised):
            return (selection("pipe-baseline", pipe) + selection("baseline-source", original)
                    + selection("revised-source", revised))

        for i, (pipe_file, original, revised) in enumerate(pairs):
            args = roles(pipe_file, original, revised)
            unpinned = review(args)
            previous = review(args, 1)
            doc = packet(unpinned, 0, f"087 ordinary review {i}")
            previous_doc = packet(previous, 0, f"085 ordinary review {i}")
            require(previous_doc == doc and previous.stdout == unpinned.stdout
                    and unpinned.stdout.endswith(b"\n") and not unpinned.stdout.endswith(b"\r\n"),
                    "unpinned 085/087 exact canonical stdout")
            require(doc.get("status") == "INTENT_CHANGE_REVIEW"
                    and doc.get("inputs") == dict(pipe_baseline_sha256=digest(pipe_file.read_bytes()),
                                                  baseline_source_sha256=digest(original.read_bytes()),
                                                  revised_source_sha256=digest(revised.read_bytes()))
                    and doc.get("origin") == "UNVERIFIED"
                    and doc.get("preparation", {}).get("independent_pin") == "NOT_PROVIDED"
                    and doc.get("preparation", {}).get("origin") == "UNVERIFIED"
                    and "instruction_request" not in doc, "complete unverified review")
            pin = digest(unpinned.stdout)
            adoption = [USE, pin]
            refuse(f"085 historical PIPE adoption {i}", args + adoption, 1)
            adopted = review(args + adoption)
            native = run(launches[0], "task-intent-prepare",
                         ["--file", str(revised), "--sha256", digest(revised.read_bytes())])
            require(adopted.returncode == native.returncode == 0 and not adopted.stderr and not native.stderr
                    and adopted.stdout == native.stdout
                    and native.stdout.endswith(os.linesep.encode("ascii")),
                    "adoption must be native FILE stdout")
            require(json.loads(native.stdout).get("status") == "UNSENT", "native packet must stay UNSENT")
            positives.append(dict(pipe_sha256=digest(pipe_file.read_bytes()), review_sha256=pin,
                                  adopted_equals_native_sha256=digest(adopted.stdout)))
            if i:
                continue
            alt_pipe, alt_original, _ = pairs[1]
            for label, options in [
                ("malformed review pin", args + [USE, "g" * 64]),
                ("uppercase review pin", args + [USE, "A" * 64]),
                ("wrong review pin", args + [USE, "0" * 64]),
                ("different authentic PIPE", roles(alt_pipe, original, revised) + adoption),
                ("wrong baseline source", roles(pipe_file, alt_original, revised) + adoption),
                ("all selections valid, old review from changed revision",
                 roles(pipe_file, original, changed) + adoption),
                ("all selections valid, old review from line-ending change",
                 roles(pipe_file, original, reline) + adoption),
                ("mixed baseline mode", args + selection("baseline-packet", pipe_file) + adoption),
                ("missing revision pin", args[:-2] + adoption),
                ("missing review pin value", args + [USE]),
                ("repeated review pin", args + adoption + adoption),
                ("repeated original selector", args + selection("baseline-source", original) + adoption),
            ]:
                refuse(label, options)
            for variant in (changed, reline):
                valid_alternative = review(roles(pipe_file, original, variant))
                require(packet(valid_alternative, 0, "repinned alternative review")["status"]
                        == "INTENT_CHANGE_REVIEW" and digest(valid_alternative.stdout) != pin,
                        "alternative is a valid but different complete review")
            clarification_args = roles(pipe_file, original, clarify)
            clarification = review(clarification_args)
            doc = packet(clarification, 2, "current CLARIFY")
            confirmed = review(clarification_args + [USE, digest(clarification.stdout)])
            require(packet(confirmed, 2, "CLARIFY notwithstanding exact review pin") == doc
                    and doc.get("status") == "CLARIFY" and doc.get("clarification_ranges")
                    and "instruction_request" not in doc and confirmed.stdout == clarification.stdout,
                    "adoption must preserve canonical CLARIFY without a request")
            refusals.append("exact CLARIFY review pin cannot adopt")
        require(snapshot(root) == scratch_before, "installed processes changed caller scratch")
        require([snapshot(root) for root in (new, old)] == installs_before,
                "installed processes changed either installation")
    print(json.dumps(dict(status="INSTALLED_PIPE_USE_REVIEWED_DRAFT_PASS_087",
                          platform=platform, ordinary_or_nonroot=True, formal_acceptance=False,
                          positive_comparisons=positives, negative_cases=refusals,
                          unpinned_085_stdout_equal=True, installed_and_witness_state_unchanged=True),
                     sort_keys=True))


if __name__ == "__main__":
    main()
