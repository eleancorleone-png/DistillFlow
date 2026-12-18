"""065 native installed witness. Public in-memory W05 fixture, no transport."""
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_hex
import stat
import subprocess
import sys
from unittest.mock import patch

BODY = b"public-fixture:installed W11"
SCOPE = ("fixture-task", "fixture-pair", "baseline", "fixture-contract")
CANDIDATE, DIRECTORY, OBSERVER, CAPTURE = ("candidate-event.json", "sealed-directory.json",
                                         "observer-receipt.json", "observed-body.bin")
LEAVES = (CANDIDATE, DIRECTORY, OBSERVER, CAPTURE)
PASS = "FIXTURE_OCCURRENCE_CORROBORATED_NOT_QUALIFIED"


def need(condition, label):
    if not condition:
        raise RuntimeError("OCCURRENCE_065_" + label)


def wire(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")


def pin(raw):
    return sha256(raw).hexdigest()


def native():
    if sys.platform == "win32":
        import ctypes
        need(not ctypes.windll.shell32.IsUserAnAdmin(), "ORDINARY_WINDOWS")
        return "windows-standard-user"
    need(sys.platform.startswith("linux") and os.geteuid() != 0, "NONROOT_LINUX")
    return "linux-nonroot"


def install(path):
    path = Path(path).resolve(strict=True)
    need(path.is_dir() and (path / "preview" / "launch.py").is_file(), "INSTALL")
    return path


def produce(installed, bundle, occurrence):
    # The orchestrator chooses occurrence before this process and preserves that
    # expectation separately; the bytes below come from the observed invocation.
    sys.path.insert(0, str(installed))
    from distillflow import channels, contracts, meter, state, synthetic
    for module in (channels, contracts, meter, state, synthetic):
        need(Path(module.__file__).resolve(strict=True) ==
             installed / "distillflow" / (module.__name__.rsplit(".", 1)[-1] + ".py"), "MODULE")
    need(occurrence.startswith("fixture-065-") and len(occurrence) == 44
         and all(ch in "0123456789abcdef" for ch in occurrence[12:]), "LABEL")
    capability = channels.AdapterCapability("fixture-065-echo", "fixture-echo", "1", "1", "1",
                                            0, len(BODY), ("text_echo",))
    qualification = channels.Qualification(capability.binding(), "supported_and_authorized",
                                           "fixture:065-fixed-qualification", 0, 2)
    endpoint = channels.SyntheticEndpoint(capability, qualification)
    fixture = contracts.SyntheticRequest("1", occurrence, BODY.decode("ascii"))
    request = channels.RouteRequest("fixture-065-project", SCOPE[0], "fixture-revision", fixture, 0)
    approval = channels.RouteApproval("fixture:065-fixed-approval", request.binding(),
                                      (capability.binding(),), 0, 0, 2,
                                      channels.SyntheticRoute.POLICY_REVISION)
    original = synthetic.EchoFixture.echo
    seen = []

    def observe(real, provided):
        answer = original(real, provided)
        seen.append((provided, answer))
        return answer

    with patch.object(synthetic.EchoFixture, "echo", observe):
        evaluation = channels.SyntheticRoute(request, (endpoint,)).evaluate(
            approval, 1, channel_id=capability.channel_id)
    decision, receipt = evaluation.decision, evaluation.receipt
    need(evaluation.fallback is None and decision is not None and receipt is not None
         and len(seen) == 1 and seen[0][0] is fixture and seen[0][1] is receipt.result
         and receipt.error is None and receipt.outcome == "fixture_success"
         and decision.approval is approval and decision.selected_channel == capability.channel_id
         and len(decision.candidates) == 1 and decision.candidates[0].disposition == "eligible"
         and decision.prior_cost_units == decision.remaining_units == 0
         and decision.request_binding == receipt.request_binding == request.binding()
         and receipt.capability is capability and receipt.qualification is qualification
         and receipt.approval_ref == approval.approval_ref
         and receipt.policy_revision == approval.policy_revision
         and receipt.decision_ref == decision.reference()
         and receipt.receipt_ref == "fixture:receipt:" + decision.reference().rsplit(":", 1)[1]
         and receipt.attempt_cost_units == receipt.full_fixture_success_cost_units == 0, "ACTUAL_ECHO")
    captured = seen[0][0].text.encode("ascii")
    echoed = receipt.result
    need(type(echoed) is contracts.SyntheticResult and echoed.fixture_id == fixture.fixture_id
         and echoed.text.encode("ascii") == captured == BODY and echoed.evidence_kind == "synthetic_only"
         and receipt.evidence_kind == "synthetic_only", "ECHO_BINDING")
    event = dict(event_id=echoed.fixture_id, step="fixture-step", source=pin(captured),
                 revision=request.task_revision, acl_epoch=1, action="send",
                 span=[0, len(captured)], tokens=1)
    collector = meter.IndependentCollector(*SCOPE)
    collector.observe(**event)
    sealed = collector.seal()
    directory = state.canonical(sealed["directory"])
    need(sealed["directory_sha256"] == pin(directory), "SEAL")
    row = dict(event=echoed.fixture_id, request_sha256=pin(captured), authority_sha256="1"*64,
               tokenizer_sha256="2"*64, renderer_sha256="3"*64, observed_tokens=1,
               spans=[[0, len(captured), "payload", 1]])
    values = {
        CANDIDATE: wire(dict(event, **dict(zip(("task", "pair", "arm", "contract"), SCOPE)))),
        DIRECTORY: directory,
        OBSERVER: wire(dict(profile="Q01-OBSERVATION-INTAKE/1", events=[row])),
        CAPTURE: captured,
    }
    for name, data in values.items():
        with (bundle / name).open("xb") as fp:
            need(fp.write(data) == len(data), "FIXTURE_WRITE")
    # Private child stdout contains no selected occurrence, request, pins or paths.
    print(wire({"status": "ECHO_BOUND", "actual_calls": len(seen), "cost_units": 0,
                "decision_and_receipt_bound": True}).decode("ascii"))


def run(cwd, script, *args):
    return subprocess.run([sys.executable, "-I", "-B", "-S", str(script), *map(str, args)],
                          cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=15, check=False)


def snapshot(root):
    output = {}
    for base, dirs, names in os.walk(root, followlinks=False):
        for name in sorted(dirs + names):
            path = Path(base) / name
            info = path.lstat()
            output[str(path.relative_to(root))] = (
                info.st_mode, info.st_nlink, info.st_size, info.st_mtime_ns,
                pin(path.read_bytes()) if stat.S_ISREG(info.st_mode) else None)
    return output


def main(installed, root):
    root = Path(root).resolve(strict=True) / "fixture-occurrence-065"
    root.mkdir(mode=0o700)
    launch = installed / "preview" / "launch.py"
    labels = tuple("fixture-065-" + token_hex(16) for _ in range(2))
    need(labels[0] != labels[1], "DISTINCT_LABELS")
    children = []
    for index, label in enumerate(labels):
        folder = root / ("producer-" + str(index))
        folder.mkdir(mode=0o700)
        child = run(root, Path(__file__).resolve(strict=True), "--produce", installed, folder, label)
        need(child.returncode == 0 and not child.stderr
             and child.stdout.splitlines() == [wire({"status": "ECHO_BOUND", "actual_calls": 1,
                        "cost_units": 0, "decision_and_receipt_bound": True})], "PRODUCER")
        # subprocess.run has waited for exit. Pins are assembled by this other
        # process using the separately held label, never read back from evidence.
        children.append({leaf: (folder / leaf).read_bytes() for leaf in LEAVES})
    base, other = children
    need(base[CAPTURE] == other[CAPTURE] == BODY
         and all(base[name] != other[name] for name in (CANDIDATE, DIRECTORY, OBSERVER)), "CONTRAST")

    def check(name, values, *, accept=False, old_pins=False, bad_pin=False, hardlink=False,
              duplicate_options=False, pins_inside=False):
        case = root / name
        case.mkdir(mode=0o700)
        bundle = case / "bundle"
        bundle.mkdir(mode=0o700)
        for leaf, raw in values.items():
            if hardlink and leaf == CAPTURE:
                alias = case / "other.bin"
                alias.write_bytes(raw)
                os.link(alias, bundle / leaf)
            else:
                (bundle / leaf).write_bytes(raw)
        pins = (bundle if pins_inside else case) / "pins.json"
        hashes = {leaf: pin((base if old_pins else values).get(leaf, base[leaf]))
                  for leaf in LEAVES}
        if bad_pin:
            hashes[OBSERVER] = "0"*64
        pins.write_bytes(wire(dict(profile="DF.FIXTURE.OCCURRENCE.PINS/1", occurrence=labels[0],
                                   sha256=hashes)))
        before = snapshot(root)
        out = run(root, launch, "fixture-occurrence-review", "--bundle-dir", bundle, "--pins", pins,
                  *(("--pins", pins) if duplicate_options else ()))
        need(snapshot(root) == before, "FILE_DRIFT")
        data = out.stdout if accept else out.stderr
        need(out.returncode == (0 if accept else 2) and not (out.stderr if accept else out.stdout)
             and 0 < len(data) <= 4096 and len(data.splitlines()) == 1, "CLI_" + name.upper())
        result = json.loads(data)
        need(result["status"] == (PASS if accept else "HOLD") and result["physical_tokens"] is None
             and result["origin"] == "UNVERIFIED" and result["pin_provenance"] == "NOT_VERIFIED"
             and all(result[k] is False for k in ("authority_proven", "execution_authorized",
                     "retry_authorized", "release_authorized", "formal_acceptance"))
             and not any(private in data for private in (labels[0].encode(), labels[1].encode(), BODY)),
             "BOUNDARIES_" + name.upper())

    check("positive", base, accept=True)

    def variant(leaf, change):
        data = json.loads(base[leaf])
        change(data)
        return {**base, leaf: wire(data)}

    check("missing", {k: v for k, v in base.items() if k != CAPTURE})
    check("changed", {**base, OBSERVER: base[OBSERVER] + b" "}, old_pins=True)
    check("wrong_pin", base, bad_pin=True)
    check("linked_leaf", base, hardlink=True)
    check("pins_overlap", base, pins_inside=True)
    check("duplicate_opt", base, duplicate_options=True)
    check("duplicate_json", {**base, CANDIDATE: b'{"task":"fixture-task",' + base[CANDIDATE][1:]})
    check("extra_event", variant(DIRECTORY, lambda d: d["events"].update(
        {labels[1]: json.loads(other[DIRECTORY])["events"][labels[1]]})))
    check("conflict", variant(DIRECTORY, lambda d: d["conflicts"].update(
        {labels[0]: d["events"][labels[0]]})))
    check("duplicate_observation", variant(OBSERVER, lambda d: d["events"].append(d["events"][0])))
    check("wrong_count", variant(OBSERVER, lambda d: d["events"][0].update(observed_tokens=2)))
    check("wrong_range", variant(OBSERVER, lambda d: d["events"][0].update(spans=[[0, 1, "payload", 1]])))
    changed_body = BODY[:-1] + b"2"
    counts = json.loads(base[DIRECTORY])
    counts["events"][labels[0]]["source"] = pin(changed_body)
    rewired = dict(base, **{CAPTURE: changed_body, DIRECTORY: wire(counts)})
    for leaf in (CANDIDATE, OBSERVER):
        row = json.loads(base[leaf])
        if leaf == OBSERVER:
            row["events"][0]["request_sha256"] = pin(changed_body)
        else:
            row["source"] = pin(changed_body)
        rewired[leaf] = wire(row)
    check("different_public_body", rewired)
    for leaf in (CANDIDATE, DIRECTORY, OBSERVER):
        check("mixed_" + leaf.split(".")[0].replace("-", "_"), {**base, leaf: other[leaf]})
    print(wire(dict(status="INSTALLED_FIXTURE_OCCURRENCE_PASS_065", native=native(),
                    producer_exited=True, fresh_installed_cli=True, positive_echo_calls=1,
                    contrast_echo_calls=1, equal_text_distinct_occurrence=True, held_cases=16,
                    zero_cost=True, files_unchanged=True, origin="UNVERIFIED",
                    independent_custody=False, physical_tokens=None, packet_relay=False,
                    execution_authorized=False, formal_acceptance=False)).decode("ascii"))


if __name__ == "__main__":
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "PYTHON_MODE")
    native()
    if len(sys.argv) == 5 and sys.argv[1] == "--produce":
        produce(install(sys.argv[2]), Path(sys.argv[3]).resolve(strict=True), sys.argv[4])
    else:
        need(len(sys.argv) == 3, "ARGUMENTS")
        main(install(sys.argv[1]), sys.argv[2])
