"""Prove the W11 fixture review calls the actually installed modules in CI."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def need(ok):
    if not ok:
        raise RuntimeError("FIXTURE_W11_CHECK_FAILED")


def main():
    _, folder = sys.argv
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    installed = Path(folder).resolve(strict=True)
    need(installed.is_dir())
    sys.path.insert(0, str(installed))
    from distillflow import fixture_evidence_review, meter, r40_q01_observation, state
    for module in (fixture_evidence_review, meter, r40_q01_observation, state):
        need(Path(module.__file__).resolve(strict=True) ==
             installed / "distillflow" / (module.__name__.rsplit(".", 1)[1] + ".py"))
    digest = lambda raw: sha256(raw).hexdigest()
    body = b"public-fixture:installed W11"
    scope = ("fixture-task", "fixture-pair", "baseline", "fixture-contract")
    dispatch = r40_q01_observation.Dispatch("fixture-event", body, "1"*64, "2"*64, "3"*64)
    pos = dict(event_id=dispatch.event, step="fixture-step", source=digest(body),
               revision="fixture-revision", acl_epoch=1, action="send",
               span=[0,len(body)], tokens=1)
    collector = meter.IndependentCollector(*scope)
    collector.observe(**pos)
    directory_pin = collector.seal()["directory_sha256"]
    event = dict(pos, **dict(zip(("task","pair","arm","contract"),scope)))
    row = dict(event=dispatch.event, request_sha256=digest(body),
               authority_sha256=dispatch.authority_sha256, tokenizer_sha256=dispatch.tokenizer_sha256,
               renderer_sha256=dispatch.renderer_sha256, observed_tokens=1,
               spans=[[0,len(body),"payload",1]])
    raw = json.dumps(dict(profile="Q01-OBSERVATION-INTAKE/1", events=[row])).encode()
    request = dict(collector=collector, scope=scope, dispatch=dispatch,
                   directory_sha256=directory_pin, observer_sha256=digest(raw),
                   observer_receipt=raw, observed_body=body, candidate_event=event,
                   step=pos["step"], revision=pos["revision"], acl_epoch=pos["acl_epoch"])
    review = fixture_evidence_review.review_fixture_send
    good = review(**request)
    wrong_occ = review(**dict(request, candidate_event=dict(event, event_id="fixture-other")))
    invalid_pin = review(**dict(request, observer_sha256="0"*64))
    need(good["status"] == "FIXTURE_SEND_CORROBORATED_NOT_QUALIFIED")
    need(wrong_occ["status"] == invalid_pin["status"] == "HOLD")
    for row in (good, wrong_occ, invalid_pin):
        need(row["physical_tokens"] is None and all(row[k] is False for k in
             ("formal_acceptance","authority_proven","execution_authorized",
              "retry_authorized","release_authorized")))
    need(collector.seal()["directory_sha256"] == directory_pin)
    print(json.dumps(dict(status="INSTALLED_W11_SYNTHETIC_REVIEW_PASS",
                          matched=good["status"], wrong_occurrence=wrong_occ["reason"],
                          wrong_pin=invalid_pin["reason"], sealed_directory_unchanged=True,
                          physical_tokens=None, formal_acceptance=False)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
