"""Native, installed 091 witness: one explicit task-only capsule, no original path."""
import base64
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def _helpers():
    path = Path(__file__).resolve().with_name("check_personal_cloud_pipe_revision_review_085.py")
    spec = importlib.util.spec_from_file_location("_df085_witness", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("missing fixed sibling 085 witness helpers")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_H = _helpers()
digest, packet = _H.digest, _H.packet
require, selection, snapshot = _H.require, _H.selection, _H.snapshot
HOLD = dict(_H.SAFETY, status="HOLD", reason="TASK_INTENT_UNAVAILABLE")
DRAFT = "DF-LOCAL-DRAFT/1"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def main():
    require(len(sys.argv) == 4, "expected NEW_INSTALL OLD_087_INSTALL SCRATCH")
    new, old, scratch = (Path(a).resolve(strict=True) for a in sys.argv[1:])
    require(new != old and new not in old.parents and old not in new.parents,
            "independent old and new installations required")
    require(all(scratch != p and p not in scratch.parents for p in (new, old)),
            "scratch outside installed trees")
    if os.name == "nt":
        require(ctypes.windll.shell32.IsUserAnAdmin() == 0, "ordinary Windows token required")
        platform = "windows"
    else:
        require(sys.platform == "linux" and os.geteuid() != 0, "non-root Linux required")
        platform = "linux"
    launches = tuple(p / "preview" / "launch.py" for p in (new, old))
    require(all(p.is_file() for p in launches), "installed launchers missing")
    installs = [snapshot(p) for p in (new, old)]
    positive, negatives = [], []
    with tempfile.TemporaryDirectory(prefix="df091-", dir=scratch) as tmp:
        root = Path(tmp).resolve()
        caller, receiver, moved = (root / n for n in ("caller", "receiver", "moved"))
        for p in (caller, receiver, moved):
            p.mkdir()

        def run(args, *, cwd=receiver, index=0, action="task-intent-prepare", raw=None):
            stdin = {"stdin": subprocess.DEVNULL} if raw is None else {"input": raw}
            return subprocess.run(
                [sys.executable, "-I", "-B", "-S", str(launches[index]), action, *args],
                cwd=cwd, capture_output=True, timeout=20, **stdin,
            )

        def put(name, raw):
            p = root / name
            p.write_bytes(raw)
            return p

        def draft_args(path, pin=None):
            return selection("draft-capsule", path, pin)

        def refuse(name, args, index=0):
            require(packet(run(args, index=index), 2, name) == HOLD, name + ": exact HOLD")
            negatives.append(name)

        def native_file(path):
            return ["--file", str(path), "--sha256", digest(path.read_bytes())]

        examples = [
            "Goal: Reconcile naïve pigment cards.\nRequirement: Retain sample 37.\n",
            "Goal: 核对温室记录。\r\nRequirement: Keep tray Ø-42.\r\n",
        ]
        jobs = []
        for i, text in enumerate(examples):
            data = text.encode("utf-8")
            original = put(f"source-{i}.txt", data)
            args = native_file(original)
            native = run(args, cwd=caller)
            native_doc = packet(native, 0, "live 056")
            require(native_doc["status"] == "UNSENT" and native_doc["origin"] == "UNVERIFIED"
                    and native_doc["representation"] == "structured"
                    and native_doc["selected_sha256"] == digest(data)
                    and native.stdout == canonical(native_doc) + os.linesep.encode("ascii"),
                    "native exact same-platform wire")
            prior_native = run(args, cwd=caller, index=1)
            require(packet(prior_native, 0, "old 056") == native_doc
                    and prior_native.stdout == native.stdout, "old 056 exact parity")
            out = run(args + ["--retain-draft"], cwd=caller)
            cap = json.loads(out.stdout)
            require(out.returncode == 0 and not out.stderr and cap ==
                    dict(schema=DRAFT, source_b64=base64.b64encode(data).decode("ascii"),
                         source_sha256=digest(data), prepared_sha256=digest(canonical(native_doc)))
                    and out.stdout == canonical(cap) + os.linesep.encode("ascii"),
                    "genuine exact 058")
            prior_cap = run(args + ["--retain-draft"], cwd=caller, index=1)
            require(prior_cap.returncode == 0 and not prior_cap.stderr
                    and prior_cap.stdout == out.stdout, "old 058 exact parity")
            saved = put(f"draft-{i}.json", out.stdout)
            request = native_doc["instruction_request"]
            require(request["source_sha256"] == digest(data)
                    and request["sha256"] == digest(base64.b64decode(request["original_b64"],
                                                                    validate=True)),
                    "native source and request pins")
            jobs.append((original, saved, native.stdout, cap, request["sha256"]))

        # Exercise the existing explicit-reference production/receiver as a genuine wrong schema.
        ref = put("reference.txt", b"Reference only: check lot 82.\n")
        source = jobs[0][0]
        ref_args = native_file(source) + ["--reference-file", str(ref), "--reference-sha256", digest(ref.read_bytes())]
        ref_doc_run = run(ref_args + ["--emit-reference-draft-capsule"], cwd=caller)
        require(ref_doc_run.returncode == 0 and not ref_doc_run.stderr
                and json.loads(ref_doc_run.stdout)["schema"] == "DF.W06.SELECTED_REFERENCE_DRAFT/1",
                "genuine existing reference capsule")
        ref_cap = put("reference-draft.json", ref_doc_run.stdout)
        receive = ["--reference-draft-capsule", str(ref_cap), "--capsule-sha256",
                   digest(ref_cap.read_bytes()), "--task-sha256", digest(source.read_bytes()),
                   "--reference-sha256", digest(ref.read_bytes())]
        old_ref, new_ref = run(receive, index=1), run(receive)
        require(packet(old_ref, 0, "old 079 receive") == packet(new_ref, 0, "new 079 receive")
                and old_ref.stdout == new_ref.stdout, "reference capsule parity")
        prep_pipe_old = run(["--stdin"], index=1, raw=examples[0].encode("utf-8"))
        prep_pipe_new = run(["--stdin"], raw=examples[0].encode("utf-8"))
        require(packet(prep_pipe_old, 0, "old PIPE") == packet(prep_pipe_new, 0, "new PIPE")
                and prep_pipe_old.stdout == prep_pipe_new.stdout, "PIPE format unaffected")
        for original, _, _, _, _ in jobs:
            original.rename(moved / original.name)

        _, saved, equal, cap, _ = jobs[0]
        body = canonical(cap)
        variants = {
            "noncanonical whitespace": body[:-1] + b" }",
            "re-pinned duplicate key": body[:-1] + b',"schema":"DF-LOCAL-DRAFT/1"}',
            "extra terminal lines": body + b"\n\n",
            "re-pinned inner source digest": canonical(dict(cap, source_sha256="0" * 64)),
            "re-pinned inner packet digest": canonical(dict(cap, prepared_sha256="0" * 64)),
            "re-pinned changed embedded source": canonical(dict(cap, source_b64=jobs[1][3]["source_b64"])),
            "re-pinned malformed base64": canonical(dict(cap, source_b64="%%%=")),
            "unknown draft schema": canonical(dict(cap, schema="DF-LOCAL-DRAFT/9")),
            "oversized file": b" " * (12 * 1024 + 1),
        }
        variant_paths = {name: put(f"bad-{i}.json", wire)
                         for i, (name, wire) in enumerate(variants.items())}
        ending_variants = [put(f"framing-{i}.json", body + ending)
                           for i, ending in enumerate((b"", b"\n", b"\r\n"))]
        managed = put("task-result.json", saved.read_bytes())
        scratch_before = snapshot(root)
        for original, capsule, expected_wire, capsule_doc, request_pin in jobs:
            require(not os.path.lexists(original), "old task path must be absent")
            opts = draft_args(capsule)
            refuse("087 missing direct resume entry", opts, 1)
            out = run(opts)
            got = packet(out, 0, "fresh restored 056")
            require(out.stdout == expected_wire and got["status"] == "UNSENT"
                    and got["origin"] == "UNVERIFIED"
                    and got["selected_sha256"] == capsule_doc["source_sha256"]
                    and got["instruction_request"]["sha256"] == request_pin
                    and digest(canonical(got)) == capsule_doc["prepared_sha256"],
                    "exact standalone reconstruction without original")
            positive.append(dict(capsule_sha256=digest(capsule.read_bytes()),
                                 source_sha256=got["selected_sha256"], request_sha256=request_pin,
                                 canonical_packet_sha256=digest(canonical(got)),
                                 same_platform_stdout_sha256=digest(out.stdout)))
        require(positive[0]["request_sha256"] != positive[1]["request_sha256"], "distinct tasks")
        for capsule in ending_variants:
            out = run(draft_args(capsule))
            require(packet(out, 0, "legacy capsule framing")["status"] == "UNSENT"
                    and out.stdout == equal, "legacy allowed wire ending")
        for name, variant in variant_paths.items():
            refuse(name, draft_args(variant))
        good = draft_args(saved)
        for name, opts in [
            ("wrong outer pin", draft_args(saved, "0" * 64)),
            ("uppercase pin", draft_args(saved, "A" * 64)),
            ("reference capsule as plain draft", draft_args(ref_cap)),
            ("relative capsule", draft_args(Path(saved.name), digest(saved.read_bytes()))),
            ("missing file", draft_args(root / "missing.json", digest(saved.read_bytes()))),
            ("directory as input", draft_args(receiver, digest(saved.read_bytes()))),
            ("managed filename", draft_args(managed)),
            ("installed path", draft_args(launches[0], digest(launches[0].read_bytes()))),
            ("missing pin", good[:-2]),
            ("missing pin value", good[:-1]),
            ("duplicate select", good + good[:2]),
            ("duplicate pin", good + good[2:]),
            ("mixed task file", good + native_file(moved / jobs[0][0].name)),
            ("mixed pipe", good + ["--stdin"]),
            ("mixed retain-draft", good + ["--retain-draft"]),
            ("mixed reference", good + receive),
        ]:
            refuse(name, opts)
        require(snapshot(root) == scratch_before and not list(receiver.iterdir()),
                "observed caller and witness files unaffected")
        require([snapshot(p) for p in (new, old)] == installs, "installed bytes unchanged")
    print(json.dumps(dict(status="INSTALLED_TASK_ONLY_DRAFT_RESUME_091_PASS",
                          platform=platform, ordinary_or_nonroot=True, formal_acceptance=False,
                          positive_comparisons=positive, negative_cases=negatives,
                          existing_056_058_079_084_wire_parity=True,
                          legacy_capsule_endings_preserved=3, original_paths_absent=True,
                          installed_and_witness_state_unchanged=True), sort_keys=True))


if __name__ == "__main__":
    main()
