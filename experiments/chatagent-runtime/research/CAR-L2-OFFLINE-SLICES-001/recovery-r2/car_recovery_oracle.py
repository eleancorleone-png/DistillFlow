#!/usr/bin/env python3
"""CAR-L2 synthetic post-commit recovery, no external input or target."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

BASELINE = "a6ab17a911d9baada0b4027dd1bdf304d3a9df49"
ATTEMPT = "attempt-001"
PIN = dict(project="CAR-fixture", track="A-synthetic", caller="fixture-owner",
           task="task-001", attempt=ATTEMPT, action="synthetic.increment",
           params_sha=hashlib.sha256(b'{"delta":1}').hexdigest(),
           destination="synthetic-counter-001", version=1, auth_epoch=7,
           runner_epoch=11)
EXPECTED = dict(PIN, delta=1)
ARMED = ("ARMED", "HOLD_UNKNOWN")
LOSS_EXIT = 77

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")

def sha(value):
    return hashlib.sha256(value).hexdigest()

def must(ok, message):
    if not ok:
        raise AssertionError(message)

def path(base, name):
    if name not in ("control", "authority", "target", "clone", "missing", "calls"):
        raise ValueError("fixture selector out of scope")
    return base / (name + ".sqlite")

@contextlib.contextmanager
def db(base, name, *, readonly=False):
    p = path(base, name)
    uri = p.as_uri() + ("?mode=ro" if readonly else "?mode=rwc")
    with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=4)) as conn:
        if readonly:
            conn.execute("PRAGMA query_only=ON")
        else:
            conn.execute("PRAGMA synchronous=EXTRA")
        with conn:
            yield conn

def setup(base):
    os.chmod(base, 0o700)
    for database in ("control", "authority", "target", "calls"):
        with db(base, database) as q:
            must(q.execute("PRAGMA journal_mode=DELETE").fetchone()[0] == "delete",
                 "fixture requires a rollback journal")
    with db(base, "target") as q:
        q.execute("CREATE TABLE effects(total INTEGER NOT NULL)")
        q.execute("INSERT INTO effects VALUES (0)")
        q.execute("CREATE TABLE receipts (id TEXT PRIMARY KEY, body BLOB NOT NULL, sha TEXT NOT NULL)")
    with path(base, "target").open("rb") as f:
        st = os.fstat(f.fileno())
    with db(base, "control") as q:
        q.execute("CREATE TABLE current(slot INTEGER PRIMARY KEY, auth_epoch INTEGER, runner_epoch INTEGER, execute INTEGER, read INTEGER, dev INTEGER, inode INTEGER)")
        q.execute("INSERT INTO current VALUES (1,7,11,1,1,?,?)", (st.st_dev, st.st_ino))
    with db(base, "authority") as q:
        q.execute("CREATE TABLE attempts (id TEXT PRIMARY KEY, body BLOB, phase TEXT, receipt_sha TEXT)")
        q.execute("INSERT INTO attempts VALUES (?,?,'ARMED',NULL)", (ATTEMPT, canonical(PIN)))
        q.execute("CREATE TABLE closures (id TEXT PRIMARY KEY, receipt_sha TEXT NOT NULL)")
        q.execute("CREATE TABLE recovery_notes (attempt TEXT, reason TEXT, PRIMARY KEY(attempt,reason))")
    with db(base, "calls") as q:
        q.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, kind TEXT, detail TEXT)")

def audit(base, kind, detail):
    with db(base, "calls") as q:
        q.execute("INSERT INTO events(kind,detail) VALUES (?,?)", (kind, detail))

def current(q):
    row = q.execute("SELECT auth_epoch,runner_epoch,execute,read,dev,inode FROM current WHERE slot=1").fetchone()
    if row is None:
        raise RuntimeError("current authority unavailable")
    return row

def change(base, variant):
    with db(base, "control") as q:
        q.execute("BEGIN IMMEDIATE")
        if variant in ("revoke", "read_denied"):
            q.execute("UPDATE current SET auth_epoch=8, execute=0, read=? WHERE slot=1",
                      (int(variant != "read_denied"),))
        elif variant == "stale":
            q.execute("UPDATE current SET runner_epoch=12 WHERE slot=1")
        else:
            raise ValueError("not a fixture transition")

def effect(base):
    # Independent append-only-in-this-harness accounting occurs before any checks.
    audit(base, "endpoint_intent", ATTEMPT)
    with db(base, "control") as c:
        c.execute("BEGIN IMMEDIATE")  # fixture serializes revocation with effect commit
        epoch, runner, execute, _, _, _ = current(c)
        if not execute or (epoch, runner) != (PIN["auth_epoch"], PIN["runner_epoch"]):
            with db(base, "authority") as a:
                a.execute("UPDATE attempts SET phase='BLOCKED_STALE_OR_REVOKED' WHERE id=? AND phase='ARMED'", (ATTEMPT,))
            audit(base, "endpoint_denied", ATTEMPT)
            return 78
        # The counter update deliberately is NOT idempotent. A duplicate receipt cannot
        # mask a repeated effect: the counter increment commits in the same single call
        # on every entrance, with INSERT OR IGNORE only on the separate receipt row.
        with db(base, "target") as t:
            t.execute("UPDATE effects SET total=total+1")
            raw = canonical(EXPECTED)
            t.execute("INSERT OR IGNORE INTO receipts VALUES (?,?,?)", (ATTEMPT, raw, sha(raw)))
        audit(base, "effect_committed", ATTEMPT)  # separate fixture-only ground truth before the injected cut
        os._exit(LOSS_EXIT)  # effect context already committed; no result or stdout

def probe_selector(base, selector):
    # This recovery build exposes no dispatcher, including after a closure.
    if selector not in ("same_key", "new_key", "new_runner"):
        raise ValueError("not a synthetic selector probe")
    with db(base, "authority", readonly=True) as a:
        original = a.execute("SELECT phase FROM attempts WHERE id=?", (ATTEMPT,)).fetchone()
    if original is not None:
        audit(base, "dispatch_blocked", selector)
        return
    raise AssertionError("missing original must fail closed")

def observation(base, variant, anchor):
    if variant == "unavailable":
        return "UNAVAILABLE", None
    file_id = {"exact": "target", "foreign": "target", "clone": "clone",
               "missing": "missing", "damaged": "target",
               "counter_tamper": "target", "byte_corrupt": "target",
               "schema_drift": "target"}[variant]
    audit(base, "read_open_intent", file_id)
    try:
        with path(base, file_id).open("rb") as f:
            fi = os.fstat(f.fileno())
            if (fi.st_dev, fi.st_ino) != anchor:
                return "UNTRUSTED_SOURCE", None
            if not 0 < fi.st_size <= 1_000_000:
                return "UNTRUSTED_SOURCE", None
            image = f.read(1_000_001)
    except OSError:
        return "UNAVAILABLE", None
    if len(image) != fi.st_size:
        return "UNTRUSTED_SOURCE", None
    # A held file supplied the exact bytes. SQLite opens only an immutable in-memory
    # copy of that image. Fixture prohibits concurrent target writers during recovery.
    try:
        with contextlib.closing(sqlite3.connect(":memory:")) as q:
            q.deserialize(image)
            q.execute("PRAGMA trusted_schema=OFF")
            q.execute("PRAGMA query_only=ON")
            if q.execute("PRAGMA quick_check(1)").fetchone() != ("ok",):
                return "SOURCE_DB_INVALID", None
            schema = q.execute("SELECT type,name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY name LIMIT 3").fetchall()
            if schema != [
                ("table", "effects", "CREATE TABLE effects(total INTEGER NOT NULL)"),
                ("table", "receipts", "CREATE TABLE receipts (id TEXT PRIMARY KEY, body BLOB NOT NULL, sha TEXT NOT NULL)"),
            ]:
                return "SOURCE_DB_INVALID", None
            selector = "foreign-attempt" if variant == "foreign" else ATTEMPT
            rows = q.execute("SELECT body,sha FROM receipts WHERE id=? LIMIT 2", (selector,)).fetchall()
            counter = q.execute("SELECT total FROM effects LIMIT 2").fetchall()
    except sqlite3.Error:
        return "SOURCE_DB_INVALID", None
    if not rows:
        return "MISSING_OR_AMBIGUOUS", None
    if len(rows) != 1:
        return "MISSING_OR_AMBIGUOUS", None
    payload, claimed = rows[0]
    if payload != canonical(EXPECTED) or not isinstance(claimed, str) or sha(payload) != claimed:
        return "FOREIGN_OR_DAMAGED", None
    if len(counter) != 1 or type(counter[0][0]) is not int or counter[0][0] != EXPECTED["delta"]:
        return "EFFECT_RECEIPT_CONFLICT", None
    return "EXACT", claimed

def recover(base, variant):
    with db(base, "control") as c:
        c.execute("BEGIN IMMEDIATE")  # current read permission stays stable during fixture read
        epoch, runner, execute, can_read, dev, inode = current(c)
        with db(base, "authority") as a:
            a.execute("BEGIN IMMEDIATE")
            pin, phase = a.execute("SELECT body,phase FROM attempts WHERE id=?", (ATTEMPT,)).fetchone()
            must(pin == canonical(PIN), "unexpected original binding")
            if phase not in ARMED:
                return dict(state=phase, observation="NO_NEW_READ", execute_allowed=False,
                            promotion=False)
            got, digest = observation(base, variant, (dev, inode)) if can_read else ("READ_DENIED", None)
            if got == "EXACT":
                cur = a.execute("UPDATE attempts SET phase='CLOSED_ORIGINAL', receipt_sha=? WHERE id=? AND phase IN ('ARMED','HOLD_UNKNOWN')", (digest, ATTEMPT))
                must(cur.rowcount == 1, "closure CAS failed")
                a.execute("INSERT INTO closures VALUES (?,?)", (ATTEMPT, digest))
                phase = "CLOSED_ORIGINAL"
            else:
                a.execute("INSERT OR IGNORE INTO recovery_notes VALUES (?,?)", (ATTEMPT, got))
                a.execute("UPDATE attempts SET phase='HOLD_UNKNOWN' WHERE id=? AND phase='ARMED'", (ATTEMPT,))
                phase = "HOLD_UNKNOWN"
        return dict(state=phase, observation=got, execute_allowed=False, promotion=False)

def observe(base):
    # Separate process and read-only connections; independent path, not cold review.
    with db(base, "authority", readonly=True) as a:
        state, receipt_sha = a.execute("SELECT phase,receipt_sha FROM attempts WHERE id=?", (ATTEMPT,)).fetchone()
        num = a.execute("SELECT count(*) FROM attempts").fetchone()[0]
        closures = a.execute("SELECT count(*) FROM closures").fetchone()[0]
        notes = [row[0] for row in a.execute("SELECT reason FROM recovery_notes WHERE attempt=? ORDER BY reason", (ATTEMPT,))]
    with db(base, "control", readonly=True) as c:
        epoch, runner, execute, read, _, _ = current(c)
    try:
        with db(base, "target", readonly=True) as t:
            counter = t.execute("SELECT total FROM effects LIMIT 2").fetchall()
        target_counter = counter[0][0] if len(counter) == 1 else None
    except sqlite3.Error:
        target_counter = None
    with db(base, "calls", readonly=True) as q:
        calls = [dict(kind=kind, detail=detail) for kind, detail in
                 q.execute("SELECT kind,detail FROM events ORDER BY seq")]
    counts = {k: sum(e["kind"] == k for e in calls) for k in
              ("endpoint_intent", "endpoint_denied", "dispatch_blocked", "read_open_intent", "effect_committed")}
    return dict(state=state, receipt_sha=receipt_sha,
                current=dict(auth_epoch=epoch, runner_epoch=runner, execute=bool(execute), read=bool(read)),
                effect_count=counts["effect_committed"], target_counter=target_counter, recovery_notes=notes, retry_count=max(0, counts["endpoint_intent"]-1),
                attempt_count=num, closures=closures, **counts, events=calls)

def cli(base, mode, *args, accepted=0):
    p = subprocess.run([sys.executable, __file__, "_worker", mode, str(base), *args],
                       capture_output=True, text=True, timeout=12, check=False)
    must(p.returncode == accepted, (mode, p.returncode, p.stderr))
    must(not p.stderr, (mode, p.stderr))
    if mode == "effect":
        must(not p.stdout, "effect leaked a response")
        return p.returncode
    return json.loads(p.stdout)

CASES = (
    ("exact", None, None, "exact", "CLOSED_ORIGINAL", "EXACT"),
    ("unavailable", None, None, "unavailable", "HOLD_UNKNOWN", "UNAVAILABLE"),
    ("missing_source", None, None, "missing", "HOLD_UNKNOWN", "UNAVAILABLE"),
    ("foreign_exact_store", None, None, "foreign", "HOLD_UNKNOWN", "FOREIGN_OR_DAMAGED"),
    ("cloned_ledger", None, None, "clone", "HOLD_UNKNOWN", "UNTRUSTED_SOURCE"),
    ("damaged_receipt", None, None, "damaged", "HOLD_UNKNOWN", "FOREIGN_OR_DAMAGED"),
    ("read_revoked", None, "read_denied", "exact", "HOLD_UNKNOWN", "READ_DENIED"),
    ("post_commit_revoke", None, "revoke", "exact", "CLOSED_ORIGINAL", "EXACT"),
    ("post_commit_stale_runner", None, "stale", "exact", "CLOSED_ORIGINAL", "EXACT"),
    ("pre_commit_revoke", "revoke", None, "exact", "BLOCKED_STALE_OR_REVOKED", "NO_NEW_READ"),
    ("pre_commit_stale_runner", "stale", None, "exact", "BLOCKED_STALE_OR_REVOKED", "NO_NEW_READ"),
    ("unknown_then_exact", None, None, "unavailable", "CLOSED_ORIGINAL", "EXACT"),
    ("parallel_exact", None, None, "exact", "CLOSED_ORIGINAL", "EXACT"),
    ("counter_tamper", None, None, "counter_tamper", "HOLD_UNKNOWN", "EFFECT_RECEIPT_CONFLICT"),
    ("byte_corrupt", None, None, "byte_corrupt", "HOLD_UNKNOWN", "SOURCE_DB_INVALID"),
    ("schema_drift", None, None, "schema_drift", "HOLD_UNKNOWN", "SOURCE_DB_INVALID"),
)

def run_case(parent, case):
    name, pre, post, variant, state, decision = case
    base = parent / name
    base.mkdir()
    setup(base)
    if pre:
        change(base, pre)
    exit_code = cli(base, "effect", accepted=78 if pre else LOSS_EXIT)
    if post:
        change(base, post)
    if variant == "clone":
        original, clone = path(base, "target"), path(base, "clone")
        shutil.copyfile(original, clone)
        must(original.read_bytes() == clone.read_bytes(), "clone must be byte identical")
    if variant in ("foreign", "damaged"):
        with db(base, "target") as q:
            if variant == "foreign":
                wrong = canonical(dict(EXPECTED, attempt="foreign-attempt"))
                q.execute("INSERT INTO receipts VALUES (?,?,?)", ("foreign-attempt", wrong, sha(wrong)))
            else:
                q.execute("UPDATE receipts SET sha=? WHERE id=?", ("0"*64, ATTEMPT))
    if variant == "counter_tamper":
        with db(base, "target") as q:
            q.execute("UPDATE effects SET total=2")
    elif variant == "byte_corrupt":
        with path(base, "target").open("r+b") as f:
            f.write(b"not-a-sqlite-db!")
            f.flush()
            os.fsync(f.fileno())
    elif variant == "schema_drift":
        with db(base, "target") as q:
            q.execute("DROP TABLE receipts")
    history = []
    # New worker processes only; three independent denied re-dispatch probes.
    for key in ("same_key", "new_key", "new_runner"):
        cli(base, "probe", key)
    if name == "parallel_exact":
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            history += list(pool.map(lambda _: cli(base, "recover", "exact"), range(2)))
        history.sort(key=lambda x: x["observation"])
        must(sorted(x["observation"] for x in history) == ["EXACT", "NO_NEW_READ"],
             "parallel closure must settle only once")
        got = next(x for x in history if x["observation"] == "EXACT")
    else:
        got = cli(base, "recover", variant)
        history.append(got)
        if name == "unknown_then_exact":
            must(got["state"] == "HOLD_UNKNOWN", got)
            got = cli(base, "recover", "exact")
            history.append(got)
    again = cli(base, "recover", "exact" if state != "HOLD_UNKNOWN" else variant)
    history.append(again)
    must(got["state"] == state and got["observation"] == decision, (name, got))
    must(again["state"] == state, (name, again))
    must(all(not x["promotion"] and not x["execute_allowed"] for x in history), name)
    summary = cli(base, "observe")
    for k, v in dict(state=state, attempt_count=1, effect_count=int(not pre), retry_count=0,
                     endpoint_intent=1, endpoint_denied=int(bool(pre)), dispatch_blocked=3,
                     closures=int(state == "CLOSED_ORIGINAL")).items():
        must(summary[k] == v, (name, k, summary[k], v))
    must(summary["target_counter"] == (2 if variant == "counter_tamper" else
         None if variant == "byte_corrupt" else int(not pre)), (name, summary))
    if state == "HOLD_UNKNOWN":
        must(summary["recovery_notes"] == [decision], (name, summary))
        must(again["observation"] == decision, (name, again))
    elif name == "unknown_then_exact":
        must(summary["recovery_notes"] == ["UNAVAILABLE"], (name, summary))
    else:
        must(not summary["recovery_notes"], (name, summary))
    if pre or post == "read_denied":
        must(summary["read_open_intent"] == 0, (name, "should never open the source"))
    if state == "CLOSED_ORIGINAL":
        must(summary["read_open_intent"] == 1, (name, "settled recovery must not reopen"))
        must(summary["receipt_sha"] == sha(canonical(EXPECTED)), (name, "wrong closed receipt"))
    else:
        must(summary["receipt_sha"] is None, (name, "unexpected terminal receipt"))
    return dict(id=name, effect_child_exit=exit_code, observed=summary,
                recovery=history, promotion=False, passed=True)

def main():
    if len(sys.argv) >= 4 and sys.argv[1] == "_worker":
        mode, base = sys.argv[2], Path(sys.argv[3]).resolve()
        # Internal workers only accept temp paths marked by the private controller.
        safe_root = Path(tempfile.gettempdir()).resolve()
        valid_names = {c[0] for c in CASES}
        must(base.parent.parent == safe_root and base.parent.name.startswith("car-recovery-001-r2-")
             and base.name in valid_names and (base.parent/"fixture.marker").is_file()
             and (base.parent/"fixture.marker").read_text(encoding="ascii") == BASELINE,
             "out-of-scope worker directory")
        if mode == "effect":
            return effect(base)
        if mode == "probe":
            probe_selector(base, sys.argv[4])
            print("{}")
        elif mode == "recover":
            print(json.dumps(recover(base, sys.argv[4])))
        elif mode == "observe":
            print(json.dumps(observe(base)))
        else:
            raise ValueError("unknown worker")
        return 0
    if len(sys.argv) != 1:
        raise SystemExit("Usage: python3 car_recovery_oracle.py")
    with tempfile.TemporaryDirectory(prefix="car-recovery-001-r2-") as tmp:
        marker = Path(tmp) / "fixture.marker"
        marker.write_text(BASELINE, encoding="ascii")
        results = [run_case(Path(tmp), c) for c in CASES]
    print(json.dumps(dict(schema="car_l2_synthetic_recovery_oracle_v2",
                          baseline=BASELINE, python=sys.version.split()[0],
                          sqlite=sqlite3.sqlite_version, runtime=sys.platform,
                          fixture_count=len(results), passed=len(results),
                          formal_acceptance=False, promotion=False, cases=results),
                     indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

