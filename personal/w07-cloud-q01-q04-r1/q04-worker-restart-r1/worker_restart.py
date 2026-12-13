"""Q04 isolated worker restart, one synthetic stream, no E/K/W or lease effects.
python -I -B worker_restart.py
Parent retains the same read-only file and current head. All processes have
the same OS identity: not independent custody or proof against admin rollback.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import threading


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pack(row):
    return json.dumps(row, sort_keys=True, separators=(',', ':')).encode('ascii')


def frame(attempt):
    # Same deterministic convention as q04-attempt-join-r1, no old inputs.
    return ('E'+attempt).encode('ascii')


def sender(attempt):
    sys.stdout.buffer.write(frame(attempt)+b'\n')
    sys.stdout.buffer.flush()
    # Parent closes its control pipe after sealing, with NO acknowledgment.
    os._exit(79 if sys.stdin.buffer.read(1) == b'' else 80)


def reader():
    # Fixed-size scoped input via stdin only. Not given evidence paths or FDs.
    request = json.loads(sys.stdin.buffer.read(2048))
    payload = bytes.fromhex(request['sample'])
    ticket = request['ticket']
    response = dict(ticket=ticket, sha256=sha(payload), size=len(payload),
                    challenge=request['challenge'])
    sys.stdout.buffer.write(pack(response))


def verify(pin, head, challenge, report):
    if not head:
        return 'HOLD_MISSING_CURRENT_HEAD'
    if head.get('phase') != 'sealed':
        return 'HOLD_UNSEALED'
    if pack(pin) != pack(head):
        return 'HOLD_HEAD_CONFLICT'
    if report.get('challenge') != challenge:
        return 'HOLD_CHALLENGE'
    if pack(report.get('ticket')) != pack(head):
        return 'HOLD_BINDING'
    if report.get('sha256') != head['raw_sha256'] or report.get('size') != 33:
        return 'HOLD_BYTES'
    return 'READBACK_ONLY'


def identity(f):
    s = os.fstat(f.fileno())
    if s.st_nlink != 1 or not s.st_ino or s.st_size != 33:
        raise ValueError('unbound object')
    return s.st_dev,s.st_ino


def require(x):
    if not x:
        raise ValueError('HOLD_TEST_FAILED')


def main():
    cmd = [sys.executable, '-I', '-B', str(Path(__file__).resolve())]
    attempt = secrets.token_hex(16)
    expected = frame(attempt)
    base = dict(epoch=secrets.token_hex(16), attempt=attempt, generation=1,
                scope='Q04_SYNTHETIC_RESTART_R1', raw_sha256=sha(expected))
    pin = dict(base, phase='sealed', previous=sha(pack(base)))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'synthetic.dat'
        with subprocess.Popen(cmd+['sender',attempt], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, close_fds=True) as first:
            timer = threading.Timer(12, first.kill)
            timer.start()
            try:
                request = first.stdout.readline(35)
                require(request == expected+b'\n')
                with path.open('xb') as f:
                    require(f.write(request[:-1]) == 33)
                    f.flush()
                    os.fsync(f.fileno())
                    original_id = identity(f)
                with path.open('rb') as held:
                    require(identity(held) == original_id and not held.writable())
                    head = dict(pin)
                    require(first.poll() is None)
                    first.stdin.close()
                    require(first.wait(timeout=6) == 79 and first.stdout.read(1) == b'')
                    timer.cancel()
                    challenge = secrets.token_hex(16)
                    sample = held.read(34)
                    require(sample == expected and held.read(1) == b'')
                    packet = dict(challenge=challenge, ticket=head, sample=sample.hex())
                    second = subprocess.run(cmd+['reader'], input=pack(packet), stdout=subprocess.PIPE,
                                            close_fds=True, timeout=8, check=True)
                    report = json.loads(second.stdout)
                    require(identity(held) == original_id and held.tell() == 33)
            finally:
                timer.cancel()
                if first.poll() is None:
                    first.kill()
    checks = {}
    def case(name, want, current=head, reply=report):
        seen = verify(pin,current,challenge,reply)
        require(seen == want)
        checks[name] = seen
    case('fresh_reader_after_sender_exit','READBACK_ONLY')
    case('old_epoch','HOLD_BINDING',reply=dict(report,ticket=dict(head,epoch='prior')))
    case('same_generation_wrong_digest','HOLD_BYTES',reply=dict(report,sha256='0'*64))
    case('missing_holder_head','HOLD_MISSING_CURRENT_HEAD',current=None)
    case('not_sealed','HOLD_UNSEALED',current=dict(head,phase='pending'))
    case('substituted_current','HOLD_HEAD_CONFLICT',current=dict(head,raw_sha256='0'*64))
    case('old_generation','HOLD_BINDING',reply=dict(report,ticket=dict(head,generation=0)))
    case('stale_challenge','HOLD_CHALLENGE',reply=dict(report,challenge='prior'))
    case('wrong_attempt','HOLD_BINDING',reply=dict(report,ticket=dict(head,attempt='other')))
    print(json.dumps(dict(scope=base['scope'],source_sha256=sha(Path(__file__).read_bytes()),
        attempt=attempt, head_sha256=sha(pack(head)), sample_sha256=sha(expected),
        sender_exit=first.returncode, reader_exit=second.returncode, ack_bytes=0, bytes=33,
        synthetic_file_writes=1, held_across_worker_exit=True, process_count_excluding_parent=2,
        binding_checks=checks, replay_count=0, original_host=False, live_ports=0,
        holder_head='volatile_trusted_parent', independent_custody=False,
        whole_host_restart_verified=False, personal_acceptance=False, formal_acceptance=False),
        indent=2, sort_keys=True))


if __name__ == '__main__':
    if len(sys.argv) == 1:
        main()
    elif sys.argv[1:] == ['reader']:
        reader()
    elif len(sys.argv) == 3 and sys.argv[1] == 'sender':
        sender(sys.argv[2])
    else:
        raise SystemExit(79)
