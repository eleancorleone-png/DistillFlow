"""Standalone synthetic replay; makes no external calls."""
import json
from test_bridge import CLI, W, R

def main():
    fixture = CLI()
    fixture.setUp()
    try:
        prepared, claim, packet = fixture.setup_claim()
        failed_code, failed = fixture.verify(fixture.observed(claim, packet, chat=W))
        duplicate_code, duplicate = fixture.cli("claim", R)
        good_code, good = fixture.verify(fixture.observed(claim, packet))
        assert (failed_code,duplicate_code,good_code) == (3,2,0)
        print(json.dumps({
            "schema":"offline-chat-synthetic-replay-v1",
            "synthetic_only":True, "live_chat_accessed":False, "external_sends":0,
            "states":[prepared["status"],claim["status"],failed["status"],good["status"]],
            "claim_dispatch_state":claim["dispatch_state"],
            "duplicate_reason":duplicate["reason"],
            "packet_sha256":prepared["packet_sha256"],
            "observed_attachment_sha256":good["verified_observation"]["attachment_sha256"],
            "observed_identity_scope":good["verified_observation"]["scope"],
        }, sort_keys=True, indent=2))
    finally:
        fixture.doCleanups()

if __name__ == "__main__":
    main()
