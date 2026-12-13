# Q01 personal R2: single-attempt journal R1

Standalone companion to df-personal-q01-candidate-r2.yml, not installed in the Windows workflow. Requires Python 3.10+ and SQLite 3.37+ (STRICT). Run `python3 -B -S test_journal.py` for an isolated new test set or `python3 -B -S journal.py PATH NONCE` for status only. The test writes JSON to stdout. It never connects or invokes a candidate. Commit, archive or overwrite nothing automatically.

Trusted local caller contract:
1. Explicitly initialize one fresh store per separately authorized new synthetic request. Retain its nonce and exact returned immutable frame externally. Never replace a missing journal or start another attempt to retry an unknown result.
2. Only the caller receiving the fresh successful return from claim() may perform one bounded fixture write. Any error means no grant. No state read, exit code, ACK hash or restart grants a write.
3. CLAIMED may mean either zero or one effect. For recovery use only readback and the same-attempt observation channel. Record the original ACK bytes and strict clean EOF via record_observation(); do not compute synthetic receipts to resolve real attempts. ACKED is a local label, not an independently authenticated outcome. If evidence is unavailable or contradictory, stop.
4. Test effects are writes to unique temporary files. Tests race four processes and exercise abrupt exits across claim, file effect, separate ACK capture and terminal commit, then verify durable state through new connections and deny additional claims. No network or Windows operation.

Limitations: not a service, global deduplication system, ACL barrier, independent witness, immutable store, native-authority qualification or anti-rollback scheme. A trusted coordinator must retain current journal identity and serialize logical task allocation. No control against deletion, full rollback, same-admin mutation, a bypassing sender, or forged ACK/EOF by the test harness. No power-loss guarantee or proof of real effects. Prior 232-byte Candidate and historical attempts remain untouched.
