"""Q04 NC05 synthetic state machine. No activation, external submissions, signing or I/O."""
from dataclasses import dataclass, replace
from hashlib import sha256
from threading import Lock
import json
import re

HOLD = 'HOLD_NO_EFFECT'
UNKNOWN = 'HOLD_UNKNOWN_NO_RETRY_NO_REENROLL'
COMPLETE = 'SYNTHETIC_READBACK_ONLY'
NS = 10**9
U64 = 2**64 - 1
ROLES = ('owner', 'issuer', 'executor', 'producer', 'observer', 'custodian', 'reader')
C1 = '73ef97b17754776e8ace59218ddc285a9df8a475425b0932b06682d7250a8bb4'
C2A = 'c60133dc410f45856197a13313a1a6a71eaf9fe6439426ca1a8ee94eb37e85ce'

def native_gate():
    return 79

def pack(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True, allow_nan=False).encode('ascii')

def digest(*parts):
    return sha256(pack(('NC05-SYNTHETIC-ONLY-v1', *parts))).hexdigest()

def uint(n):
    return type(n) is int and 0 <= n <= U64

def cap(t0, expiry):
    if not uint(t0) or not uint(expiry) or not 0 < t0 < expiry:
        return None
    end = t0 + min(30*NS, expiry - t0)
    return end if end - t0 > 10*NS else None

def descriptor(i):
    # (generation, slot, target, operation, mask, count, expected result)
    g, k = divmod(i-1, 5)
    return (g+1, 4*g+k if k else 0, *(
        ('-', 'start', 0, 0, 0), ('U', 'read', 1, 64, 0),
        ('U', 'deny', 2, 0, 5), ('R', 'deny', 2, 0, 5),
        ('UR', 'marker', 2, 64, 0))[k])

PLAN = tuple(descriptor(i) for i in range(1, 16))
NONCE = digest('fixture nonce; fixed, not fresh')
ATTEMPT = digest('fixture attempt', NONCE)[:32]
OBJECTS = tuple(digest('fixture file', g, o) for g in (1,2,3) for o in ('U','R','UR'))
ROOT = digest('fixture namespace and held identities', OBJECTS)
ROLE_PINS = tuple(digest('fixture role', r) for r in ROLES)
BASE = dict(schema='q04_nc05_admission_v1', profile='personal_local_test', lane='Q04_NC05_ONLY',
            attempt_id=ATTEMPT, manifest_sha256=digest('fixture', C1, C2A, PLAN, NONCE, ROLE_PINS, ROOT),
            host_boot_binding=digest('fixture host/boot/session/clock'),
            executor_sid_binding=ROLE_PINS[2], root_object_binding=ROOT,
            issued_ns=NS, deadline_ns=31*NS, revocation_epoch=1)
CONSUME = digest('consume', BASE, 1)
WIRE = dict(BASE, consume_receipt_sha256=CONSUME)

def shape_only(d):
    """Decoded map diagnostic only. Not an ingress, approval or signature verifier."""
    if type(d) is not dict or len(d) != len(WIRE) or any(type(k) is not str for k in d):
        return False
    if set(d) != set(WIRE):
        return False
    for k, v in d.items():
        if k in ('issued_ns','deadline_ns','revocation_epoch'):
            if not uint(v) or v == 0:
                return False
        elif type(v) is not str:
            return False
        elif k in ('schema', 'profile', 'lane'):
            if v != WIRE[k]:
                return False
        else:
            width = 32 if k == 'attempt_id' else 64
            if len(v) != width or not re.fullmatch('[a-f0-9]+', v) or not int(v,16):
                return False
    return cap(d['issued_ns'], d['deadline_ns']) == d['deadline_ns']

def inventory(done):
    result = []
    for j, obj in enumerate(OBJECTS):
        g, k = divmod(j,3)
        if k < 2:
            data = bytes.fromhex(digest('synthetic peer', obj))*2
        elif done >= 4*(g+1):
            data = b'NC05-M01' + bytes.fromhex(NONCE) + bytes((g+1, 4*(g+1))) + bytes(22)
        else:
            data = bytes(64)
        result.append((obj, data.hex()))
    return tuple(result)

def sample(seq, reservation):
    g, slot, target, op, mask, count, result = PLAN[seq-1]
    common = dict(reservation=reservation, producer=ROLE_PINS[3], observer=ROLE_PINS[4],
                  process=digest('fixture generation', CONSUME, g), spec=PLAN[seq-1])
    if not slot:
        return pack(dict(common, parent=digest('fixture generation', CONSUME, g-1)))
    pre, post = inventory(slot-1), inventory(slot)
    idx = 3*(g-1) + ('U','R','UR').index(target)
    pins = (digest('open', reservation), digest('policy' if op=='deny' else 'io', reservation))
    data = pre[idx][1] if op=='read' else post[idx][1] if op=='marker' else ''
    return pack(dict(common, pre=pre, post=post, target=OBJECTS[idx], pins=pins, data=data))

@dataclass(frozen=True)
class State:
    phase: str = 'EMPTY'
    epoch: int = 1
    time: int = NS
    consumed: str = ''
    entries: tuple = ()       # (reservation, tick, raw synthetic copy, seal, readback)
    terminal: str = ''
    joined: str = ''

def witness(s):
    return digest('fixture outside checkpoint', s.phase, s.epoch, s.time,
                  s.consumed, s.entries, s.terminal, s.joined)

def reservation(seq, now, prior):
    return digest('reserve', CONSUME, seq, now, PLAN[seq-1], prior)

def checked_prefix(s):
    """Recompute all links and synthetic originals, including role-separated pins."""
    if s.consumed != CONSUME or len(s.entries)>15:
        return False
    prior, last, seen = CONSUME, NS, set()
    for i, (claim,t,raw,seal,read) in enumerate(s.entries, 1):
        if not uint(t) or not last <= t < BASE['deadline_ns']-10*NS:
            return False
        if claim != reservation(i,t,prior) or raw != sample(i,claim).decode('ascii'):
            return False
        if seal != digest('custody', ROLE_PINS[5], claim, raw):
            return False
        expected = digest('reader', ROLE_PINS[6], seal)
        if read != expected and not (read == '' and i==len(s.entries) and s.phase=='SEALED'):
            return False
        for pin in json.loads(raw).get('pins',()):
            if pin in seen:
                return False
            seen.add(pin)
        last, prior = t, read
    return last <= s.time and (len(s.entries)!=15 or len(seen)==24)

def terminal(s):
    return digest('fixture terminal and owned drain model', CONSUME, s.entries, ROLE_PINS[5])

