# Q04 T1 / C0 separate replay
- Both originals fetched from pinned GitHub commits and hashed with Git blob format before running.
- T1: commit 9da32c589de8aa1fb75ab6d1d924f2bc5e173b69, blob 419dd7f285ee7df96007f771b32cb905cfbcb4b0; 2 positive and 70 negative synthetic cases; expected diagnostic-only exit 79.
- C0: commit e25ba27370b34ea062ef2d42ff12a4437573015c, blob 9f076d02c4f4c6a2510570d2bc3e29a2ee18f67a; 1 exact match, 84 rejects on author suite.
- Eight separate probes: C0 via fresh CLI on exact, appended-byte, prefixed-zero-byte, and empty input (all exit 79; only exact shape matches, none can dispatch); T1 fail-closed on four malformed ordinary Python values.
- Replay ran under isolated cloud Python stdlib. No native host change, Windows process, SCM service or real credentials. Separate replay by coordinator, not a claim of organizational independence or native acceptance.
