"""Offline 065 readback of a fixed public fixture occurrence, not provenance."""

from hmac import compare_digest
import json
from pathlib import Path
import re
import sys

from .fixture_evidence_review import _review_fixture_data
from .meter import _reconcile_directory
from .personal_rt_coverage_cli import _installed_inputs
from .r40_q01_observation import Dispatch
from .state import canonical, digest
from .task_result_handoff import _read_stable

_PROFILE = "DF.FIXTURE.OCCURRENCE.PINS/1"
_BODY = b"public-fixture:installed W11"
_SCOPE = ("fixture-task", "fixture-pair", "baseline", "fixture-contract")
_STEP, _REVISION, _ACL_EPOCH, _COUNT = "fixture-step", "fixture-revision", 1, 1
# Inert profile identities from the existing installed W11 fixture.
_AUTHORITY, _TOKENIZER, _RENDERER = ("1" * 64, "2" * 64, "3" * 64)
_EVENT, _DIRECTORY, _OBSERVER, _CAPTURE = (
    "candidate-event.json", "sealed-directory.json", "observer-receipt.json", "observed-body.bin")
_LIMITS = {_EVENT: 4096, _DIRECTORY: 8192, _OBSERVER: 8192, _CAPTURE: len(_BODY)}
_OCCURRENCE = re.compile(r"fixture-065-[0-9a-f]{32}", re.ASCII)
_SHA256 = re.compile(r"[a-f0-9]{64}", re.ASCII)


def _need(condition):
    if not condition:
        raise ValueError("invalid fixed fixture evidence")


def _exact(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def _unique(pairs):
    out = {}
    for key, value in pairs:
        _need(key not in out)
        out[key] = value
    return out


def _invalid_constant(_):
    raise ValueError("invalid JSON constant")


def _decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                      parse_constant=_invalid_constant)


def _pins_from(raw):
    obj = _decode(raw)
    _need(type(obj) is dict and obj.keys() == {"profile", "occurrence", "sha256"}
          and obj["profile"] == _PROFILE and _exact(_OCCURRENCE, obj["occurrence"]))
    pins = obj["sha256"]
    _need(type(pins) is dict and pins.keys() == _LIMITS.keys()
          and all(_exact(_SHA256, pin) for pin in pins.values()))
    return obj["occurrence"], pins


def _report(status):
    return dict(status=status, origin="UNVERIFIED", pin_provenance="NOT_VERIFIED",
                physical_tokens=None, authority_proven=False, execution_authorized=False,
                retry_authorized=False, release_authorized=False, formal_acceptance=False)


def _check(occurrence, pins, evidence):
    _need(pins.keys() == evidence.keys() == _LIMITS.keys() and all(
        compare_digest(digest(evidence[name]), pin) for name, pin in pins.items()))
    body = evidence[_CAPTURE]
    _need(body == _BODY)
    event = _decode(evidence[_EVENT])
    directory = _decode(evidence[_DIRECTORY])
    _need(type(event) is dict and type(event.get("tokens")) is int and event["tokens"] == _COUNT
          and type(directory) is dict and directory.keys() == {"scope", "events", "conflicts"}
          and directory["scope"] == list(_SCOPE)
          and type(directory["conflicts"]) is dict and not directory["conflicts"]
          and type(directory["events"]) is dict and directory["events"].keys() == {occurrence}
          and canonical(directory["events"][occurrence]) == canonical(event)
          and canonical(directory) == evidence[_DIRECTORY])
    observed = _decode(evidence[_OBSERVER])
    _need(type(observed) is dict and observed.keys() == {"profile", "events"}
          and type(observed["events"]) is list and len(observed["events"]) == 1
          and type(observed["events"][0]) is dict
          and canonical(observed["events"][0].get("spans")) ==
          canonical([[0, len(_BODY), "payload", _COUNT]]))
    result = _review_fixture_data(
        reconcile=lambda rows: _reconcile_directory(directory, _SCOPE, pins[_DIRECTORY], rows),
        scope=_SCOPE, dispatch=Dispatch(occurrence, _BODY, _AUTHORITY, _TOKENIZER, _RENDERER),
        directory_sha256=pins[_DIRECTORY], observer_sha256=pins[_OBSERVER],
        observer_receipt=evidence[_OBSERVER], observed_body=body, candidate_event=event,
        step=_STEP, revision=_REVISION, acl_epoch=_ACL_EPOCH, exact_observation=True)
    _need(result["status"] == "FIXTURE_SEND_CORROBORATED_NOT_QUALIFIED")
    return _report("FIXTURE_OCCURRENCE_CORROBORATED_NOT_QUALIFIED")


def _read_review(bundle_arg, pins_arg, installed_root):
    bundle, pins_path = _installed_inputs(bundle_arg, pins_arg, installed_root, files=_LIMITS)
    occurrence, pins = _pins_from(_read_stable(pins_path, 4096))
    evidence = {name: _read_stable(bundle / name, limit) for name, limit in _LIMITS.items()}
    return _check(occurrence, pins, evidence)


def main(argv=None, *, installed_root=None):
    try:
        args = list(sys.argv[1:] if argv is None else argv)
        _need(installed_root is not None and len(args) == 4
              and set(args[0::2]) == {"--bundle-dir", "--pins"})
        inputs = dict(zip(args[0::2], args[1::2]))
        output = _read_review(inputs["--bundle-dir"], inputs["--pins"], Path(installed_root))
        print(canonical(output).decode("utf-8"), flush=True)
        return 0
    except (Exception, KeyboardInterrupt):
        print(canonical(_report("HOLD")).decode("utf-8"), file=sys.stderr)
        return 2
