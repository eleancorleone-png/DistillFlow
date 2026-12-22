"""Dormant 188 transaction entry: requires audited caller and existing protected roles."""
import json
import os
from pathlib import Path
import sys

import relay
from s3_guarded_once import Hold, Trial

REPOSITORY = "eleancorleone-png/DistillFlow"
REF = "refs/heads/experiment/aws-custody-probe"
# Published synthetic intent from fixed 140 fixture at 84546b4, not inferred from received bytes.
EXPECTED_SYNTHETIC_BODY = relay.digest(relay.canonical(dict(
    status="LOCAL_PREVIEW_ONLY", current="REVISION", intent=[
        dict(role="goal", text="Count synthetic lighthouse cards."),
        dict(role="confirmed", text="Keep the north stack last."),
        dict(role="confirmed", text="Keep all of the west stack.")])) + b"\n")


def expected_ready(recipient, run, source):
    return relay.digest(relay.canonical(dict(
        scope="DF188-READER-READY-1", repo=REPOSITORY, ref=REF, source=source,
        run=run, attempt=1, recipient_sha256=relay.digest(recipient.encode("ascii")))))


def file_claim(root, scope, action):
    # The audited parent creates this reserved directory in runner-only scratch.
    # A fresh job attempt requires a new owner decision; this local guard cannot
    # distinguish a deliberate new dispatch outside the reviewed launch gate.
    runner = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    supplied = Path(root)
    if (not supplied.is_absolute() or supplied.resolve(strict=True) != supplied
            or supplied.parent != runner or not supplied.is_dir()
            or not relay.fmt("df188-guard-[0-9a-f]{32}", supplied.name)
            or action not in ("WRITE","READ")):
        return False
    path = supplied / (scope["run"] + "-" + action.lower() + ".claim")
    try:
        with path.open("xb") as f:
            f.write(relay.canonical(dict(scope=scope["source"], action=action)))
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        return False
    return True


def native_reserve(raw):
    relay.require(type(raw) is bytes and 0 < len(raw) <= 32768)
    prepared = json.loads(raw, object_pairs_hook=relay.unique)
    relay.require(type(prepared) is list and len(prepared) == 4
                  and all(type(x) is str for x in prepared))
    reserve = json.loads(prepared[0], object_pairs_hook=relay.unique)
    relay.require(type(reserve) is dict and reserve.keys() ==
                 {"occurrence","binding","project_id","current","expected_body_sha256"}
                 and reserve["current"] == "REVISION"
                 and reserve["expected_body_sha256"] == EXPECTED_SYNTHETIC_BODY
                 and relay.fmt("[0-9a-f]{32}", reserve["occurrence"]))
    return reserve


def check_native(raw, scope, verify_codec):
    try:
        reserve = native_reserve(raw)
        if (scope["occurrence"] != reserve["occurrence"] or len(raw) != scope["size"]
                or relay.digest(raw) != scope["sha256"]):
            return False
        # Existing pinned product verifier validates exact bytes, raw request,
        # typed ID, preview response, intent hash and observed CLEAN receipt.
        # It raises on a mismatch; it does not attest who observed terminal.
        verify_codec(raw, reserve, scope["sha256"])
        return True
    except Exception:
        return False


def pinned_context(record, source, run):
    relay.require(type(record) is dict)
    # The authenticated 'needs' job supplies commitment(s) from this single run,
    # not a version from any listing. Never infer a version from a bare hash.
    return dict(source=source, run=run, key=f"synthetic/{run}.json",
                occurrence=record["occurrence"], size=record["size"], sha256=record["sha256"])


def context_hash(scope):
    return relay.digest(relay.canonical(scope))


def write_trial(*, age, recipient, raw, scope, target, ready, verifier, factory, claim):
    # Caller checks complete native account, profile, fixture, sources and ACL
    # cleanup before piping the exact four-part envelope here. No data reread.
    cipher, version = Trial(claim).write(factory, scope=scope, **target, sealed=raw,
        reader_proof=ready,
        verify_ready=lambda seen, want: seen == expected_ready(recipient, want["run"], want["source"]),
        verify_native=lambda value, want: check_native(value, want, verifier),
        make_packet=lambda record, **pins: relay.wrap(age,recipient,record,**pins))
    return dict(ciphertext=cipher, version_digest=version, scope_commitment=context_hash(scope))


def read_trial(*, age, recipient, identity, transmitted, source, run,
               target, ready, verify_retained_version, factory, claim):
    relay.require(ready == expected_ready(recipient,run,source))
    record = relay.decode_record(age, identity, transmitted["ciphertext"])
    scope = pinned_context(record,source,run)
    relay.require(context_hash(scope) == transmitted["scope_commitment"])

    exact_version = relay.validate(record, **dict(scope,version_sha256=transmitted["version_digest"]))
    def final_verify(raw, context):
        reserve = native_reserve(raw)
        if reserve["occurrence"] != context["occurrence"]:
            return False
        pin = {k: record[k] for k in ("key","version","version_sha256","size","sha256","occurrence")}
        pin.update(binding=reserve["binding"], project_id=reserve["project_id"], current=reserve["current"])
        return verify_retained_version(pin=pin, reserve=reserve, version=exact_version,
                                       raw=raw) == "LOCAL_RETAINED_VERSION_MATCH"
    return Trial(claim).read(factory, scope=scope, **target,
        version_digest=transmitted["version_digest"], ciphertext=transmitted["ciphertext"],
        decrypt=lambda packet, **pins: record, verify_native=final_verify)
