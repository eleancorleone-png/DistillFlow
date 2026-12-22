"""Authorize a new future recipient from the existing protected Reader identity; no AWS."""
import os
import sys
from pathlib import Path

import relay
from reader_ready import self_check


def main():
    try:
        e = os.environ
        repo, ref = e["GITHUB_REPOSITORY"], e["GITHUB_REF"]
        source, run = e["GITHUB_SHA"], e["GITHUB_RUN_ID"]
        relay.require(
            repo == "eleancorleone-png/DistillFlow"
            and ref == "refs/heads/experiment/aws-custody-probe"
            and e["GITHUB_EVENT_NAME"] == "push"
            and e["GITHUB_RUN_ATTEMPT"] == "1"
            and "ACTIONS_ID_TOKEN_REQUEST_TOKEN" not in e
            and "ACTIONS_ID_TOKEN_REQUEST_URL" not in e
            and relay.fmt("[a-f0-9]{40}", source)
            and relay.fmt("[1-9][0-9]{0,19}", run)
            and len(sys.argv) == 3
        )
        age, keygen = map(Path, sys.argv[1:3])
        identity = e.pop("DF188_READER_IDENTITY")
        relay.require(relay.fmt("AGE-SECRET-KEY-PQ-1[0-9A-Z]{58}", identity))
        recipient = relay.invoke(
            keygen, ["-y"], (identity + "\n").encode("ascii"), 2048
        ).strip().decode("ascii")
        relay.require(relay.fmt("age1pq1[0-9a-z]{1952}", recipient))
        ready = self_check(age, keygen, recipient, identity,
                           repo=repo, ref=ref, source=source, run=run)
        del identity
        digest = relay.digest(recipient.encode("ascii"))
        with open(e["GITHUB_OUTPUT"], "a", encoding="ascii") as stream:
            stream.write(f"recipient={recipient}\n")
            stream.write(f"recipient_sha256={digest}\n")
            stream.write(f"reader_ready={ready}\n")
    except Exception:
        raise SystemExit("HOLD_DF188_READER_BOOTSTRAP") from None
    print("DF188_READER_BOOTSTRAP_NO_AWS")


if __name__ == "__main__":
    main()
