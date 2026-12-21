"""Isolated Reader readiness check. No AWS or operation on evidence."""
import os
from pathlib import Path
import secrets
import sys

import relay


def self_check(age, keygen, public_key, identity, *, repo, ref, source, run):
    relay.require(relay.fmt("age1pq1[0-9a-z]{1952}", public_key))
    relay.require(relay.fmt("AGE-SECRET-KEY-PQ-1[0-9A-Z]{58}", identity))
    relay.require(relay.invoke(keygen, ["-y"], (identity + "\n").encode("ascii"),
                               2048).strip() == public_key.encode("ascii"))
    nonce = secrets.token_hex(32)
    context = dict(source=source, run=run, occurrence=nonce, key=f"synthetic/{run}.json",
                   size=1, sha256=relay.digest(nonce.encode()),
                   version_sha256=relay.digest(nonce.encode()))
    value = dict(context, schema="DF188-EXACT-1", version=nonce)
    packet = relay.wrap(age, public_key, value, **context)
    relay.require(relay.unwrap(age, identity, packet, **context) == value)
    return relay.digest(relay.canonical(dict(scope="DF188-READER-READY-1",
        repo=repo, ref=ref, source=source, run=run, attempt=1,
        recipient_sha256=relay.digest(public_key.encode()))))


def main():
    try:
        repo, ref = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_REF"]
        relay.require(repo == "eleancorleone-png/DistillFlow"
                      and ref == "refs/heads/experiment/aws-custody-probe"
                      and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
                      and "ACTIONS_ID_TOKEN_REQUEST_TOKEN" not in os.environ
                      and "ACTIONS_ID_TOKEN_REQUEST_URL" not in os.environ)
        age, keygen, recipient_file = map(Path, sys.argv[1:4])
        with recipient_file.open("rb") as stream:
            public_key = stream.read(2048).decode("ascii").strip()
        receipt = self_check(age, keygen, public_key, os.environ.pop("DF188_READER_IDENTITY"),
                             repo=repo, ref=ref, source=os.environ["GITHUB_SHA"],
                             run=os.environ["GITHUB_RUN_ID"])
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="ascii") as stream:
            stream.write(f"reader_ready={receipt}\n")
    except Exception:
        raise SystemExit("HOLD_DF188_READER_READY_NO_AWS") from None
    print("DF188_READER_READY_NO_AWS")


if __name__ == "__main__":
    main()
