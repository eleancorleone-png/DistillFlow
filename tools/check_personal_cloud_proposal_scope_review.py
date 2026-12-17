"""Installed 038 witness. Only short public synthetic inputs; never run fixtures."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys


def pin(raw):
    return sha256(raw).hexdigest()


def need(ok, cause):
    if not ok:
        raise RuntimeError(cause)


def wire(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def run(launcher, cwd, flags):
    return subprocess.run([sys.executable, "-I", "-B", "-S", str(launcher),
                           "proposal-scope-review", *flags], cwd=cwd,
                          stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=20, check=False)


def record_tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and not p.is_symlink()}


def flags(source, base, proposal, patch, target, symbol):
    return ["--source", str(source), "--source-sha256", pin(base), "--proposal", str(proposal),
            "--proposal-sha256", pin(patch), "--target", target, "--symbol", symbol]


def verify(launcher, root):
    root.mkdir()
    # The harmless top-level exception on the second input would make an
    # execution unsuccessful. It is never a benchmark/helper module.
    cases = [
        (
            "sample-a.py", "enclose", 'def enclose():\r\n    # preserved: 月\r\n    return "旧"\r\n# end\r\n',
            '"旧"', '"新"', '--- a/sample-a.py\n+++ b/sample-a.py\n@@ -1,4 +1,4 @@\n def enclose():\n'
                            '     # preserved: 月\n-    return "旧"\n+    return "新"\n # end'
        ),
        (
            "sample-b.py", "béta", 'raise RuntimeError("STATIC_FIXTURE_MUST_NOT_RUN")\ndef béta(): return 17 # kept',
            "17", "231", '--- a/sample-b.py\n+++ b/sample-b.py\n@@ -1,2 +1,2 @@\n'
                           ' raise RuntimeError("STATIC_FIXTURE_MUST_NOT_RUN")\n'
                           '-def béta(): return 17 # kept\n+def béta(): return 231 # kept'
        ),
    ]
    results = []
    for idx, (target, symbol, source_text, old, new, diff) in enumerate(cases):
        place = root / ("case-" + str(idx))
        place.mkdir()
        base = source_text.encode("utf-8")
        patch = wire({"before": old, "after": new})
        source, proposal = place / "original.py", place / "suggestion.json"
        source.write_bytes(base)
        proposal.write_bytes(patch)
        at = base.index(old.encode())
        before_end = at + len(old.encode())
        after_end = at + len(new.encode())
        proposed = base[:at] + new.encode() + base[before_end:]
        original = record_tree(root)
        argv = flags(source, base, proposal, patch, target, symbol)
        # A moved option group demonstrates agreement on an option-set
        # contract rather than relying on the witness's argument order.
        p = run(launcher, root, argv[4:] + argv[:4])
        need(p.returncode == 0 and not p.stderr and p.stdout.count(b"\n") == 1,
             "SCOPE_TRACE_PREVIEW")
        got = json.loads(p.stdout)
        expected = dict(status="STATIC_SCOPE_MATCH", source_sha256=pin(base),
                        proposal_sha256=pin(patch), proposed_sha256=pin(proposed),
                        range=dict(start=at, before_end=before_end, after_end=after_end),
                        target=target, symbol=symbol, diff=diff, execution="NOT_RUN",
                        authorized_dispatch=False, release=False, formal_acceptance=False,
                        origin="UNVERIFIED")
        need(got == expected and all(type(v) is int for v in got["range"].values())
             and all(got[x] is False for x in ("authorized_dispatch", "release", "formal_acceptance")),
             "SCOPE_TRACE_EXACT")
        need(record_tree(root) == original, "SCOPE_TRACE_WRITES")
        results.append({k: got[k] for k in ("source_sha256", "proposal_sha256",
                                           "proposed_sha256", "range")})

    edge = root / "refusals"
    edge.mkdir()
    src, change = edge / "original.py", edge / "suggestion.json"
    base = b"def primary():\n    return 29\n\ndef neighbor():\n    return 31\n# tail\n"
    src.write_bytes(base)
    accepted = wire({"before": "return", "after": "return 37"})
    change.write_bytes(accepted)
    controls = []

    def refuses(label, opts):
        snapshot = record_tree(root)
        names = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
        p = run(launcher, root, opts)
        need(p.returncode == 2 and not p.stdout and p.stderr.count(b"\n") == 1
             and json.loads(p.stderr) == {"status": "HOLD", "execution": "NOT_RUN",
                                         "authorized_dispatch": False, "release": False},
             "SCOPE_TRACE_REFUSAL_" + label)
        need(record_tree(root) == snapshot and
             sorted(str(p.relative_to(root)) for p in root.rglob("*")) == names,
             "SCOPE_TRACE_REFUSAL_WRITES")
        controls.append(label)

    args = flags(src, base, change, accepted, "original.py", "primary")
    refuses("AMBIGUOUS", args)
    bad = args.copy()
    bad[3] = "0" * 64
    refuses("SOURCE_PIN", bad)
    bad = args.copy()
    bad[7] = "0" * 64
    refuses("PROPOSAL_PIN", bad)
    refuses("DUPLICATE_OPTION", args + ["--target", "ignored.py"])
    for label, patch in (
        ("DUPLICATE_KEY", b'{"before":"29","before":"29","after":"37"}'),
        ("EQUAL", wire({"before": "return 29", "after": "return 29"})),
        ("HEADER", wire({"before": "def primary():", "after": "def primary(n):"})),
        ("CROSS_BOUNDARY", wire({"before": "29\n\ndef neighbor():", "after": "37\n\ndef neighbor():"})),
        ("TAIL", wire({"before": "# tail\n", "after": "# changed\n"})),
        ("INVALID_JSON", b"not a json candidate"),
    ):
        change.write_bytes(patch)
        refuses(label, flags(src, base, change, patch, "original.py", "primary"))
    refuses("NON_REGULAR", flags(edge, b"", change, accepted, "original.py", "primary"))
    if sys.platform.startswith("linux"):
        link = edge / "linked.py"
        link.symlink_to(src)
        refuses("SYMLINK", flags(link, base, change, accepted, "original.py", "primary"))
    return dict(status="INSTALLED_PROPOSAL_SCOPE_REVIEW_038", public_nonpreset_samples=results,
                refusal_cases=controls, private_fixture_bytes_unchanged=True,
                no_execution_observation="TOP_LEVEL_HARMLESS_FAILURE_NOT_TRIGGERED_NOT_OS_TELEMETRY",
                formal_acceptance=False, release=False)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    print(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True))
