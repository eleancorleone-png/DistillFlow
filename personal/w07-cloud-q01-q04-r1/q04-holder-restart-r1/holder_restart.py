"""Q04 synthetic receipt recovery after holder exit. Never grants or executes.
Run: python -I -B holder_restart.py. See README.md for assumptions.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
from dataclasses import dataclass
import shutil


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pack(row):
    return json.dumps(row, sort_keys=True, separators=(',', ':')).encode('ascii')


def frame(attempt):
    # Same deterministic convention as q04-attempt-join-r1, no old inputs.
    return ('E'+attempt).encode('ascii')


ZERO = '0'*64


@dataclass(frozen=True)
class Pin:
    epoch: str
    generation: int
    digest: str

    def wire(self):
        return [self.epoch,self.generation,self.digest]


def valid_hex(x, n):
    return type(x) is str and len(x)==n and all(c in '0123456789abcdef' for c in x) and x!='0'*n


def advance(old, new):
    if (type(old) is not Pin or type(new) is not Pin or old.generation!=1 or
            new.generation!=2 or old.epoch!=new.epoch or old.digest==new.digest):
        raise ValueError('HOLD_MONOTONICITY')
    return new


def entry(epoch,n,attempt,raw,prior):
    return pack(dict(scope='Q04_SEALED_SYNTHETIC_ONLY', epoch=epoch, generation=n,
                     phase='sealed', attempt=attempt, previous=prior, size=33, sha256=sha(raw)))


def create(path,data):
    with path.open('xb') as f:
        if f.write(data)!=len(data):
            raise OSError('short write')
        f.flush()
        os.fsync(f.fileno())


def publish(d, epoch, attempts):
    # Sole writer of two pre-determined, distinct synthetic records, once.
    if len(attempts)!=2 or not valid_hex(epoch,32) or not all(valid_hex(a,32) for a in attempts):
        raise ValueError('input')
    d.mkdir(exist_ok=False)
    prior = ZERO
    for n, attempt in enumerate(attempts,1):
        raw = frame(attempt)
        encoded = entry(epoch,n,attempt,raw,prior)
        create(d/f'{n}.raw',raw)
        create(d/f'{n}.json',encoded)
        prior = sha(encoded)
        tmp = d/'pending'
        create(tmp,pack([epoch,n,prior]))
        os.replace(tmp,d/'latest')
    return 'TWO_RECORDS_WRITTEN'


def read(path, cap):
    with path.open('rb') as f:
        data = f.read(cap+1)
        if len(data)>cap or os.fstat(f.fileno()).st_nlink!=1:
            raise ValueError('size or link count')
        return data


def recover(d, expected):
    # The trusted caller supplies exactly one current anchor through the
    # test harness. Never bootstrap a pin from latest or a restored file.
    if expected is None:
        return 'HOLD_NO_EXTERNAL_HEAD'
    if (type(expected) is not list or len(expected)!=3 or
            not valid_hex(expected[0],32) or type(expected[1]) is not int or
            expected[1] not in (1,2) or not valid_hex(expected[2],64)):
        return 'HOLD_PIN_FORMAT'
    epoch,generation,root = expected
    try:
        if read(d/'latest',160)!=pack(expected):
            return 'HOLD_HEAD_CONFLICT'
        prior = ZERO
        seen = set()
        for n in range(1,generation+1):
            encoded = read(d/f'{n}.json',512)
            attempt = json.loads(encoded)['attempt']
            raw = read(d/f'{n}.raw',33)
            if (not valid_hex(attempt,32) or attempt in seen or
                    raw!=frame(attempt) or encoded!=entry(epoch,n,attempt,raw,prior)):
                return 'HOLD_ORIGINAL_CONFLICT'
            seen.add(attempt)
            prior = sha(encoded)
        if prior!=root or read(d/'latest',160)!=pack(expected):
            return 'HOLD_CHAIN_CONFLICT'
        return 'READBACK_ONLY'
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return 'HOLD_ORIGINAL_UNAVAILABLE'


def worker():
    body = json.loads(sys.stdin.buffer.read(1024))
    d = Path('fixture')
    if body[0]=='publish':
        result = publish(d,*body[1:])
    elif body[0]=='read':
        result = recover(d,body[1])
    else:
        raise ValueError('unknown')
    print(result)


def run():
    # Frozen outside the target before publication, not inferred from output.
    epoch = secrets.token_hex(16)
    attempts = [secrets.token_hex(16),secrets.token_hex(16)]
    a,b = attempts
    before = Pin(epoch,1,sha(entry(epoch,1,a,frame(a),ZERO)))
    current = advance(before,Pin(epoch,2,sha(entry(epoch,2,b,frame(b),before.digest))))
    results = {}
    readers = 0
    def invoke(cwd, message):
        nonlocal readers
        if message[0]=='read':
            readers += 1
        child = subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve()),'child'],
            input=pack(message), stdout=subprocess.PIPE, cwd=cwd, close_fds=True, timeout=8, check=True)
        return child.stdout.decode('ascii').strip()

    def query(cwd, pin, proposed, source):
        # The trust decision belongs to the surviving caller, not the holder.
        # 'source' is a synthetic test tag, NOT a source authentication API.
        if source!='caller' or type(pin) is not Pin or pin!=current or proposed!=pin:
            return 'HOLD_UNTRUSTED_PIN'
        return invoke(cwd,['read',pin.wire()])

    def case(name, actual, expected):
        if actual!=expected:
            raise ValueError(name+' unexpected '+actual)
        results[name]=actual

    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        d=root/'fixture'
        if invoke(root,['publish',epoch,attempts])!='TWO_RECORDS_WRITTEN':
            raise ValueError('publish unknown; no retry')
        # The original writer has exited. Every read below has a fresh process.
        case('fresh_holder',query(root,current,current,'caller'),'READBACK_ONLY')
        case('missing_pin',invoke(root,['read',None]),'HOLD_NO_EXTERNAL_HEAD')
        case('provider_unavailable',query(root,None,current,'offline'),'HOLD_UNTRUSTED_PIN')
        case('same_controller_substitute',query(root,before,before,'restored_target'),'HOLD_UNTRUSTED_PIN')
        case('same_generation_changed_pin',query(root,current,Pin(epoch,2,before.digest),'caller'),'HOLD_UNTRUSTED_PIN')
        case('revived_old_external_pin',query(root,before,before,'caller'),'HOLD_UNTRUSTED_PIN')
        def copy(name):
            sub=root/name
            shutil.copytree(d,sub/'fixture')
            return sub
        older=copy('old')
        for f in ('2.raw','2.json'):
            (older/'fixture'/f).unlink()
        (older/'fixture'/'latest').write_bytes(pack(before.wire()))
        case('whole_target_rollback',query(older,current,current,'caller'),'HOLD_HEAD_CONFLICT')
        # Limit demonstration: bypassing the assumed freshness boundary IN THE
        # MODEL ONLY leaves exactly the same verifier input as a valid old state.
        case('counterexample_if_caller_also_rolled_back',
             invoke(older,['read',before.wire()]),'READBACK_ONLY')
        changed=copy('altered')
        (changed/'fixture'/'2.raw').write_bytes(frame(a))
        case('same_size_replacement',query(changed,current,current,'caller'),'HOLD_ORIGINAL_CONFLICT')
        gap=copy('gap')
        (gap/'fixture'/'1.raw').unlink()
        case('lost_prior_original',query(gap,current,current,'caller'),'HOLD_ORIGINAL_UNAVAILABLE')
        missing=copy('headless')
        (missing/'fixture'/'latest').unlink()
        case('lost_local_head',query(missing,current,current,'caller'),'HOLD_ORIGINAL_UNAVAILABLE')
        stale=copy('stale')
        (stale/'fixture'/'latest').write_bytes(pack(before.wire()))
        case('stale_head_only',query(stale,current,current,'caller'),'HOLD_HEAD_CONFLICT')
    print(json.dumps(dict(scope='synthetic_local_holder_restart', platform=sys.platform,
        source_sha256=sha(Path(__file__).read_bytes()), writer_exits=1, fresh_reader_exits=readers,
        sealed_synthetic_records=2, current_head=current.digest, previous_head=before.digest,
        tests=results, counterexample_detected_by_verifier=False, caller_pin_trusted_by_assumption=True,
        external_provider_verified=False, same_admin_resistance=False, host_restart=False,
        private_storage='discarded_temporary', live_port_count=0, authorization=False,
        personal_acceptance=False, formal_acceptance=False),indent=2,sort_keys=True))


if __name__=='__main__':
    if sys.argv[1:]==['child']:
        worker()
    elif not sys.argv[1:]:
        run()
    else:
        raise SystemExit(79)
