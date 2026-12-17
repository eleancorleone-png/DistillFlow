"""Actual installed 039 ordinary-account witness; never runs input Python."""
from base64 import b64decode, b64encode
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def pin(raw):
    return sha256(raw).hexdigest()


def inventory(path):
    return {p.relative_to(path).as_posix(): p.read_bytes() if p.is_file() else None
            for p in path.rglob("*") if not p.is_symlink()}


_READER = """from base64 import b64decode
from hashlib import sha256
import json, sys
from pathlib import Path
def pairs(rows):
    v = dict(rows)
    if len(v) != len(rows):
        raise ValueError()
    return v
raw = Path(sys.argv[1]).read_bytes()
assert len(raw) <= 20000 and sha256(raw).hexdigest() == sys.argv[2]
r = json.loads(raw, object_pairs_hook=pairs)
data = b64decode(r.pop('proposed_utf8_b64'), validate=True)
assert sha256(data).hexdigest() == r['proposed_sha256']
r['byte_count'] = len(data)
print(json.dumps(r, ensure_ascii=True, sort_keys=True))
"""


def prepare(root, i, base, old, new, target, symbol):
    input_dir = root / ("input-" + str(i))
    input_dir.mkdir()
    source = input_dir / "original.py"
    patch = input_dir / "proposal.json"
    raw_patch = json.dumps({"before": old, "after": new}, ensure_ascii=False).encode()
    source.write_bytes(base)
    patch.write_bytes(raw_patch)
    a, b = old.encode(), new.encode()
    start = base.index(a)
    exact = base[:start] + b + base[start + len(a):]
    flags = ["--source", str(source), "--source-sha256", pin(base), "--proposal", str(patch),
             "--proposal-sha256", pin(raw_patch), "--target", target, "--symbol", symbol]
    expect = {"schema":"DF.PROPOSAL_REVIEW_COPY/1", "source_sha256":pin(base),
              "proposal_sha256":pin(raw_patch),"proposed_sha256":pin(exact),
              "target":target,"symbol":symbol, "execution":"NOT_RUN","origin":"UNVERIFIED",
              "purpose":"MANUAL_REVIEW_ONLY","byte_count":len(exact),
              "range":{"start":start,"before_end":start+len(a),"after_end":start+len(b)}}
    return flags, expect, exact


def cmd(launcher, flags, output):
    return [sys.executable, "-I", "-B", "-S", str(launcher),
            "proposal-review-copy", *flags, "--output", str(output)]


def dialogue(command, root, output, answer, before_answer=None):
    with subprocess.Popen(command, cwd=root, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        with ThreadPoolExecutor(1) as waiting:
            try:
                first = waiting.submit(child.stdout.readline).result(timeout=20)
                details = json.loads(first)
                need(details["status"] == "CONFIRM" and details["timeout_seconds"] == 60
                     and Path(details["output"]) == output and not output.exists()
                     and re.fullmatch("CONFIRM COPY [0-9a-f]{64}", details["challenge"]),
                     "COPY_039_CURRENT_CONFIRMATION")
                if before_answer is not None:
                    before_answer()
                text = answer(details).encode("ascii") + b"\n"
                out, err = child.communicate(input=text, timeout=25)
                return details, child.returncode, out, err
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=5)


def canonical(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def independent_copy(expected, exact):
    row = {key: value for key, value in expected.items() if key != "byte_count"}
    return canonical(dict(row, proposed_utf8_b64=b64encode(exact).decode("ascii")))


def verify_receiver(launcher, root, former, groups, platform):
    receiver = root / "receiver"
    receiver.mkdir()
    cwd = receiver / "empty"
    cwd.mkdir()
    retired = root / "sender-retired"
    former.rename(retired)
    need(not former.exists(), "COPY_045_OLD_DIRECTORY_ABSENT")
    staged = []
    for idx, (source, patch, actual, expected, exact) in enumerate(groups, 1):
        case = receiver / str(idx)
        case.mkdir()
        leaf, proposal, artifact = [case / name for name in ("original.py", "proposal.json", "copy.json")]
        for path, body in ((leaf, source), (proposal, patch), (artifact, actual)):
            path.write_bytes(body)
        need(actual == independent_copy(expected, exact), "COPY_045_CANONICAL_BYTES")
        flags = ["--source", str(leaf), "--source-sha256", pin(source),
                 "--proposal", str(proposal), "--proposal-sha256", pin(patch),
                 "--target", expected["target"], "--symbol", expected["symbol"],
                 "--copy", str(artifact), "--copy-sha256", pin(actual)]
        want = {k: expected[k] for k in ("target", "symbol", "range", "source_sha256",
                                        "proposal_sha256", "proposed_sha256")}
        want.update(status="MATCH", origin="UNVERIFIED", execution="NOT_RUN",
                    authorized_dispatch=False, release=False, copy_sha256=pin(actual))
        staged.append((flags, want, actual))
    (receiver / "unselected.txt").write_bytes(b"unselected synthetic neighbor\n")

    def call(flags, label, wanted=None):
        before = inventory(root)
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", str(launcher),
                               "proposal-review-copy-verify", *flags],
                              cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        need(inventory(root) == before and not list(cwd.iterdir()) and not former.exists(),
             "COPY_045_FILES_" + label)
        need(all(str(x).encode() not in proc.stdout + proc.stderr for x in (receiver, cwd, former, retired))
             and b"proposed_utf8_b64" not in proc.stdout + proc.stderr
             and b"STATIC_ONLY" not in proc.stdout + proc.stderr, "COPY_045_DISCLOSURE_" + label)
        if wanted is None:
            need(proc.returncode == 2 and not proc.stdout and json.loads(proc.stderr)
                 == dict(status="HOLD", execution="NOT_RUN", authorized_dispatch=False, release=False),
                 "COPY_045_HOLD_" + label)
        else:
            need(proc.returncode == 0 and not proc.stderr and len(proc.stdout.splitlines()) == 1
                 and json.loads(proc.stdout) == wanted, "COPY_045_MATCH_" + label)

    for idx, (flags, want, _) in enumerate(staged, 1):
        call(flags, str(idx), want)
    first, _, raw = staged[0]
    second, _, other = staged[1]
    need(pin(raw) != pin(other), "COPY_045_DISTINCT_ARTIFACTS")
    call([*first[:-4], *second[-4:]], "OTHER_VALID_COPY_CORRECT_PIN")
    changed = b"# different synthetic static result\n"
    mutated = json.loads(raw)
    mutated.update(proposed_utf8_b64=b64encode(changed).decode("ascii"), proposed_sha256=pin(changed))
    negative = ["OTHER_VALID_COPY_CORRECT_PIN"]
    for label, body in (("INNER_CHANGED_OUTER_REPINNED", canonical(mutated)),
                        ("OVERSIZE", b" " * 16385), ("BAD_FORMAT", b"not json")):
        leaf = receiver / (label + ".json")
        leaf.write_bytes(body)
        call([*first[:-4], "--copy", str(leaf), "--copy-sha256", pin(body)], label)
        negative.append(label)
    for i, label in ((3, "WRONG_SOURCE_PIN"), (7, "WRONG_PROPOSAL_PIN"), (15, "WRONG_COPY_PIN")):
        args = first.copy()
        args[i] = ("0" if args[i][0] != "0" else "1") + args[i][1:]
        call(args, label)
        negative.append(label)
    for label, args in (
        ("SAME_ENTITY", [*first[:-4], "--copy", first[1], "--copy-sha256", first[3]]),
        ("RELATIVE_COPY", [*first[:-4], "--copy", "copy.json", *first[-2:]]),
        ("MISSING_PIN", first[:-2]), ("DUPLICATE_PIN", [*first, *first[-2:]]),
        ("UNKNOWN_OPTION", [*first, "--output", str(receiver / "must-not-exist")]),
    ):
        call(args, label)
        negative.append(label)
    return {"status": "INSTALLED_PROPOSAL_REVIEW_COPY_VERIFY_PASS_045",
            "input_source": platform, "independent_new_processes": True,
            "former_directory_absent": True, "source_proposal_copy_and_neighbor_unchanged": True,
            "process_file_telemetry": "not_measured", "positive": [want for _, want, _ in staged],
            "negative": negative, "cross_host_same_run_transfer": False,
            "release": False, "formal_acceptance": False}


def verify(launcher, root, receiver=False):
    root.mkdir()
    parent = root
    if receiver:
        root = parent / "sender"
        root.mkdir()
    a = 'def store():\r\n    # 保留\r\n    return "例一"\r\n# 尾部\r\n'.encode()
    b = ('raise RuntimeError("STATIC_ONLY")\n'
         'def át(): return 41 # tail').encode()
    f1, e1, bytes1 = prepare(root, 1, a, '"例一"', '"结果一"', "alpha.py", "store")
    f2, e2, bytes2 = prepare(root, 2, b, "41", "203", "beta.py", "át")
    inputs = [(a, Path(f1[5]).read_bytes(), e1, bytes1), (b, Path(f2[5]).read_bytes(), e2, bytes2)]
    actual = []
    if sys.platform.startswith("linux"):
        need(os.geteuid() != 0, "COPY_039_LINUX_REAL_NONROOT")
        out = root / "must-not-exist"
        snapshot = inventory(root)
        p = subprocess.run(cmd(launcher, f1, out), cwd=root, input=b"", capture_output=True, timeout=20)
        record = json.loads(p.stderr)
        need(p.returncode == 2 and not p.stdout and record["status"] == "HOLD"
             and inventory(root) == snapshot and not out.exists(), "COPY_039_LINUX_WRITE_GATE")
        receipt = {"status":"LINUX_REVIEW_COPY_REFUSED_039","nonroot":True,
                   "no_new_files":True,"formal_acceptance":False}
        if receiver:
            groups = [(src, patch, independent_copy(expected, exact), expected, exact)
                      for src, patch, expected, exact in inputs]
            receipt["receiver_045"] = verify_receiver(launcher, parent, root, groups,
                                                     "INDEPENDENT_LINUX_SYNTHETIC_BYTES")
        return receipt
    need(os.name == "nt", "COPY_039_WINDOWS_REQUIRED")
    kept = []
    old = None
    for idx, (flags, expected, exact) in enumerate(((f1,e1,bytes1),(f2,e2,bytes2)), 1):
        output = root / ("output-" + str(idx))
        snapshot = inventory(root)
        d, code, out, err = dialogue(cmd(launcher, flags, output), root, output, lambda x: x["challenge"])
        old = d["challenge"]
        row = json.loads(out)
        leaf = output / "proposal-review-copy.json"
        need(code == 0 and not err and out.count(b"\n") == 1
             and row["status"] == "REVIEW_COPY_SAVED" and Path(row["path"]) == leaf
             and d["artifact_sha256"] == row["artifact_sha256"] == pin(leaf.read_bytes())
             and d["range"] == expected["range"], "COPY_039_PUBLICATION")
        need(inventory(root) == {**snapshot, output.name:None,
                                 output.name + "/" + leaf.name:leaf.read_bytes()}, "COPY_039_WRITES")
        observer = root / "reader"
        observer.mkdir(exist_ok=True)
        before = inventory(root)
        checked = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", _READER,
                                  str(leaf), row["artifact_sha256"]], cwd=observer,
                                 stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        need(checked.returncode == 0 and not checked.stderr and json.loads(checked.stdout) == expected
             and b64decode(json.loads(leaf.read_bytes())["proposed_utf8_b64"], validate=True) == exact
             and inventory(root) == before, "COPY_039_EXACT_SEPARATE_READ")
        # Supplying the record as an old edit specification must fail without
        # creating an output, even though a caller supplies the artifact pin.
        refused = subprocess.run([sys.executable, "-I", "-B", "-S", str(launcher), "preview",
                                  "--spec", str(leaf), "--manifest-sha256", row["artifact_sha256"],
                                  "--out", str(observer / "must-not-exist.json")], cwd=observer,
                                 stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        need(refused.returncode != 0 and inventory(root) == before, "COPY_039_NOT_OLD_SPEC")
        kept.append({**expected, "artifact_sha256":row["artifact_sha256"]})
        actual.append(leaf.read_bytes())
    for label, answer in (("BLANK", ""), ("CANCEL", "CANCEL"), ("STALE", old)):
        target = root / ("deny-" + label)
        snapshot = inventory(root)
        _, code, _, _ = dialogue(cmd(launcher, f1, target), root, target, lambda _: answer)
        need(code == 2 and inventory(root) == snapshot and not target.exists(), "COPY_039_" + label)
    # Drift after the actual challenge, then provide its exact fresh answer.
    target = root / "deny-drift"
    proposal = Path(f1[5])
    amended = b'{"before":"ignored","after":"changed"}'
    _, code, _, _ = dialogue(cmd(launcher, f1, target), root, target, lambda x:x["challenge"],
                            before_answer=lambda:proposal.write_bytes(amended))
    need(code == 2 and not target.exists() and proposal.read_bytes() == amended, "COPY_039_DRIFT")
    for label, flags, target in (("PIN", f1, root / "deny-pin"),
                                 ("EXISTS", f2, root / "output-1"),
                                 ("OVERLAP", f2, root / "input-2" / "deny-overlap")):
        before = inventory(root)
        p = subprocess.run(cmd(launcher, flags, target), cwd=root,
                           input=b"", capture_output=True, timeout=20)
        need(p.returncode == 2 and not p.stdout and inventory(root) == before, "COPY_039_" + label)
    receipt = {"status":"INSTALLED_PROPOSAL_REVIEW_COPY_039","samples":kept,
            "scripted_current_challenge_not_identity":True,"readback_new_process":True,
            "no_old_spec_conversion":True,"negative":["BLANK","CANCEL","STALE","DRIFT","PIN","EXISTS","OVERLAP"],
            "formal_acceptance":False,"release":False}
    if receiver:
        groups = [(src, patch, raw, expected, exact)
                  for (src, patch, expected, exact), raw in zip(inputs, actual)]
        receipt["receiver_045"] = verify_receiver(launcher, parent, root, groups,
                                                 "ACTUAL_039_ORDINARY_WINDOWS_GENERATION")
    return receipt


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4) or (len(sys.argv) == 4 and sys.argv[3] != "--verify-receiver"):
        raise SystemExit(2)
    print(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2]), receiver=len(sys.argv) == 4), sort_keys=True))
