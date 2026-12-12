"""W07 synthetic only. Linux: python3 -IB runner.py. No caller inputs or external effects.
Concept pin b902a61ba9e490fc9266e9956390bf2b3643560d (not a checkout or integration).
Two cooperating logical stores, same host and uid. No trust, independent custody, power-loss,
common rollback, Windows, real service, or product qualification claims. The single-use
admission write is a prerequisite; no recovery guarantee before that first commit.
"""
import fcntl
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from contextlib import closing, contextmanager

CTX = mp.get_context("spawn")
REQUEST = "synthetic/grant1/epoch1/attempt1/+1"
CRASH = 73
FILES = ("A.db", "B.db")
HOLD = "HOLD_UNKNOWN"
MATCH = "RECONCILED_READ_ONLY"
REVOKED = "REVOKED"
DENY = "DENIED"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


@contextmanager
def fence(root, writer):
    # Cooperative same-host lock; process death releases it.
    fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if writer else fcntl.LOCK_SH)
        yield
    finally:
        os.close(fd)


def init(root):
    for file in FILES:
        with closing(sqlite3.connect(root / file)) as db:
            db.execute("CREATE TABLE log(seq INTEGER PRIMARY KEY, event TEXT UNIQUE, binding TEXT)")


def rows(root):
    both = []
    for file in FILES:
        with closing(sqlite3.connect((root / file).as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            both.append(db.execute("SELECT seq,event,binding FROM log ORDER BY seq").fetchall())
    return both


def entry(side, seq, event, request):
    return (seq, event, digest(f"{side}:{seq}:{event}:{request}"))


def expected(events, request):
    out = [[], []]
    for side, kind in events:
        log = out[side]
        log.append(entry(side, len(log) + 1, kind, request))
    return out


def append(root, side, kind, cut):
    path = root / FILES[side]
    name = "AB"[side] + ":" + kind
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        seq = db.execute("SELECT count(*)+1 FROM log").fetchone()[0]
        db.execute("INSERT INTO log VALUES(?,?,?)", entry(side, seq, kind, REQUEST))
        if cut == "before:" + name:
            os._exit(CRASH)
        db.commit()
        if cut == "after:" + name:
            os._exit(CRASH)


# Spend heads do not constitute dispatch or effect evidence.
DONE = ((0, "intent"), (0, "spend"), (1, "spend"), (0, "dispatch"), (1, "effect+1"))
STOP = ((0, "revoke_intent"), (0, "revoke"), (1, "revoke"))


def act(root, op, cut="", reverse=False, request=REQUEST):
    try:
        with fence(root, op != "read"):
            state = rows(root)
            if op == "read":
                if state == expected(DONE, request):
                    return MATCH
                if state == expected(STOP, request):
                    return REVOKED
                return HOLD
            if state != [[], []] or op not in ("consume", "revoke"):
                return DENY
            plan = list(DONE if op == "consume" else STOP)
            if reverse:
                plan[1], plan[2] = plan[2], plan[1]
            for side, event in plan:
                append(root, side, event, cut)
            return "ACK_" + op
    except (sqlite3.Error, OSError):
        return HOLD


def worker(out, barrier, root, op, cut, reverse, request):
    if barrier:
        barrier.wait(timeout=20)
    out.send(act(root, op, cut, reverse, request))
    out.close()


def check(ok, detail):
    if not ok:
        raise AssertionError(detail)


def run(root, op, cut="", reverse=False, request=REQUEST, racers=1):
    barrier = CTX.Barrier(racers) if racers > 1 else None
    children = []
    for _ in range(racers):
        reader, writer = CTX.Pipe(duplex=False)
        p = CTX.Process(target=worker, args=(writer, barrier, root, op, cut, reverse, request))
        p.start()
        writer.close()
        children.append((p, reader))
    results = []
    for p, reader in children:
        p.join(timeout=30)
        check(p.exitcode == (CRASH if cut else 0), (op, cut, p.exitcode))
        if cut:
            try:
                reader.recv()
            except EOFError:
                pass
            else:
                raise AssertionError("unexpected acknowledgment")
        else:
            results.append(reader.recv())
        reader.close()
        p.close()
    return results


def hashes(root):
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in root.iterdir() if path.is_file()}


def probe(root, verdict, request=REQUEST):
    before = hashes(root)
    got = run(root, "read", request=request)
    check(got == [verdict] and hashes(root) == before, (got, verdict, "reconcile"))
    # A separate negative admission probe, not a retry in the recovery path.
    refused = run(root, "consume")
    check(refused == [DENY] and hashes(root) == before, (refused, "second admission"))


def main():
    cases = []
    for op, plan, terminal in (("consume", DONE, MATCH), ("revoke", STOP, REVOKED)):
        for reverse in (False, True):
            order = list(plan)
            if reverse:
                order[1], order[2] = order[2], order[1]
            for i, (side, event) in enumerate(order):
                # The first record pins admission. Reverse order only differs for the two heads.
                if reverse and i not in (1, 2):
                    continue
                for when in (("after",) if i == 0 else ("before", "after")):
                    cut = when + ":" + "AB"[side] + ":" + event
                    n = i + int(when == "after")
                    verdict = terminal if n == len(plan) else HOLD
                    with tempfile.TemporaryDirectory(prefix="w07-") as d:
                        root = Path(d)
                        init(root)
                        run(root, op, cut, reverse)
                        probe(root, verdict)
                        check(rows(root) == expected(order[:n], REQUEST), (op, cut, "prefix"))
                        cases.append(dict(op=op, order="BA" if reverse else "AB", cut=cut,
                                          exit=CRASH, result=verdict, logs=[[v[1] for v in log]
                                          for log in rows(root)]))
    for mode in ("consume", "revoke", "race", "wrong_binding", "missing_B", "effect_mismatch"):
        with tempfile.TemporaryDirectory(prefix="w07-") as d:
            root = Path(d)
            init(root)
            op = "revoke" if mode == "revoke" else "consume"
            k = 6 if mode == "race" else 1
            writers = sorted(run(root, op, racers=k))
            check(writers == ["ACK_" + op] + [DENY] * (k-1), writers)
            check(rows(root) == expected(STOP if op == "revoke" else DONE, REQUEST), mode)
            verdict = REVOKED if mode == "revoke" else MATCH
            if mode == "missing_B":
                (root / FILES[1]).rename(root / "offline.db")
                before = hashes(root)
                check(run(root, "read") == [HOLD] and hashes(root) == before, mode)
                check(run(root, "consume") == [HOLD] and hashes(root) == before, mode)
                verdict = HOLD
            else:
                if mode == "effect_mismatch":
                    with closing(sqlite3.connect(root / FILES[1])) as db:
                        db.execute("UPDATE log SET binding='wrong' WHERE event='effect+1'")
                        db.commit()
                    verdict = HOLD
                if mode == "wrong_binding":
                    verdict = HOLD
                probe(root, verdict, REQUEST + "/other" if mode == "wrong_binding" else REQUEST)
            cases.append(dict(control=mode, writers=writers, result=verdict))
    print(json.dumps(dict(synthetic_only=True, formal_acceptance=False, windows="not_run",
                          source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                          python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                          passed=len(cases), abrupt_exits=sum("cut" in c for c in cases),
                          cases=cases), indent=2))


if __name__ == "__main__":
    main()
