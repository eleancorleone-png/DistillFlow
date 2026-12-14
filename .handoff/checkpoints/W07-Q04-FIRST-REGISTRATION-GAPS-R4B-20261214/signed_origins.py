"""Authenticated *input* adapter for the R8 synthetic read-only join.

The host must independently supply the three admitted public keys, two
fresh challenges, current archive pins, clock and protected Node runtime.
NOT a registrar, key distribution service, live grant, freshness source
or historical verdict. No private keys, generation of signatures, runtime
selection by a receipt, effect, consumption or retry in this module.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from typing import Protocol

import persistent_readback as r8
import preparation as p
from nc05_release import canonical
from storage import Hold

ROLES = ("history", "authority", "revocation")
# R8 reconfirms the authority before its independent revocation source.
ORDER = tuple((r, "before") for r in ROLES) + (("authority","confirm"),("revocation","confirm"),("history","confirm"))
DOMAIN = "DF6/W07/Q04/synthetic-origin/v1"
LIMIT = p.SIZE + 2048

# Reuse the B2 public_verify.cjs Ed25519 JWK/verify primitive. Input is
# exactly 32 detached public-key bytes || 64 signature bytes || body.
_NODE = """
const {createPublicKey,verify} = require('node:crypto');
const b = require('node:fs').readFileSync(0);
const key = createPublicKey({format:'jwk',key:{kty:'OKP',crv:'Ed25519',
    x:b.subarray(0,32).toString('base64url')}});
if (!verify(null,b.subarray(96),key,b.subarray(32,96))) process.exit(1);
process.stdout.write('verified');
"""


class FreshChallenge(Protocol):
    """Host supplies the second challenge after all initial readings."""
    def read(self) -> str: ...


@dataclass(frozen=True, slots=True, repr=False)
class Trust:
    history: bytes
    authority: bytes
    revocation: bytes
    confirm_challenge: str | FreshChallenge
    node: Path
    node_sha256: str


class LaterPin(Protocol):
    """Read an independently supplied next checkpoint, never mint it locally."""
    def read(self) -> tuple[r8.Archive, str]: ...


@dataclass(frozen=True, slots=True, repr=False)
class Origin:
    archive: r8.Archive
    before: str
    # Either replay an existing sealed pair, or load a separate host pin
    # only at confirmation. Neither proves the host challenges are fresh.
    confirm: str | None = None
    later: LaterPin | None = None


class Clock(Protocol):
    def sample(self) -> tuple[str, int]: ...


def _require(ok):
    if not ok:
        raise Hold("unconfirmed source")


def _runtime(trust):
    node = trust.node
    _require(isinstance(node, Path) and node.is_absolute()
             and node.name.lower() == ("node.exe" if os.name == "nt" else "node")
             and node.resolve(strict=True) == node and p.pin(trust.node_sha256))
    digest = sha256()
    with node.open("rb") as f:
        for part in iter(lambda:f.read(1024*1024), b""):
            digest.update(part)
    _require(digest.hexdigest() == trust.node_sha256)
    return node


def _verify(node, key, raw):
    _require(type(raw) is bytes and 64 < len(raw) <= LIMIT)
    env = {k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","WINDIR","TMP","TEMP")}
    result = subprocess.run([str(node), "-e", _NODE], input=key + raw, env=env,
                            timeout=10, capture_output=True, check=True)
    _require(result.stdout == b"verified" and not result.stderr)
    body = raw[64:]
    value = json.loads(body.decode("ascii"), object_pairs_hook=p.duplicate_free)
    _require(canonical(value) == body and type(value) is list and len(value) == 10)
    return value


class _Session:
    def __init__(self, trust, origins, current, pins, readiness, clock):
        _require(type(trust) is Trust and type(origins) is tuple and len(origins) == 3
                 and r8.join._valid(current))
        keys = (trust.history,trust.authority,trust.revocation)
        _require(all(type(k) is bytes and len(k) == 32 and any(k) for k in keys) and len(set(keys)) == 3)
        _require(all(type(o) is Origin and p.pin(o.before) and (
            (p.pin(o.confirm) and o.before != o.confirm and o.later is None)
            or (o.confirm is None and o.later is not None)) for o in origins))
        _require(len({o.archive.identity for o in origins}) == 3)
        if all(o.later is not None for o in origins):
            _require(type(trust.confirm_challenge) is not str)
            self.challenge = None
        else:
            _require(all(o.later is None for o in origins) and p.pin(trust.confirm_challenge)
                     and trust.confirm_challenge != current.challenge)
            self.challenge = trust.confirm_challenge
        self.sources = dict(zip(ROLES,zip(keys,origins)))
        self.trust, self.current, self.pins, self.clock = trust, current, pins, clock
        self.clock_id = dict(zip(r8.join.ready.FIELDS,readiness))["clock"]
        self.index = self.last_issued = self.last_now = 0
        self.node = None

    def read(self, role, phase):
        _require(self.index < len(ORDER) and ORDER[self.index] == (role, phase))
        self.index += 1
        key, origin = self.sources[role]
        before = phase == "before"
        archive, final = origin.archive, origin.confirm
        if not before and final is None:
            if self.challenge is None:
                self.challenge = self.trust.confirm_challenge.read()
                _require(p.pin(self.challenge) and self.challenge != self.current.challenge)
            # A host may supply a later append, not a different authority
            # store or a locally derived replacement for a missing pin.
            archive, final = origin.later.read()
            old = origin.archive
            _require(type(archive) is r8.Archive and archive.identity == old.identity
                     and archive.store.file == old.store.file and archive.device == old.device
                     and archive.inode == old.inode and archive.generation == old.generation+1
                     and p.pin(final) and final != origin.before)
        digests = {origin.before} if final is None else {origin.before, final}
        # Never hold a source lock across read phases. An unpinned change
        # must invalidate confirmation rather than be hidden by our lock.
        with r8._snapshot(archive,digests,LIMIT) as records:
            raw = records[origin.before if before else final]
        if self.node is None:
            self.node = _runtime(self.trust)
        values = _verify(self.node,key,raw)
        cut = self.current
        _require(values[:8] == [DOMAIN,role,phase,sha256(key).hexdigest(),
                               cut.challenge if before else self.challenge,
                               None if before else origin.before,
                               [cut.context,cut.challenge,cut.authority_head,cut.revocation_head],
                               self.clock_id])
        issued, payload = values[8:]
        sample = self.clock.sample()
        _require(type(sample) is tuple and len(sample) == 2 and sample[0] == self.clock_id)
        now = sample[1]
        _require(type(issued) is int and type(now) is int
                 and self.pins.not_before <= issued <= now < self.pins.expires
                 and issued >= self.last_issued and now >= self.last_now)
        self.last_issued, self.last_now = issued, now
        if role == "history":
            _require(type(payload) is dict)
            return canonical(payload)
        if role == "authority":
            _require(p.exact(payload, ("registration","authorization")))
            return r8.join.Reading(cut, payload["registration"], payload["authorization"], issued)
        _require(p.exact(payload, ("issuer","generation","revoked")))
        return r8.Revocation(cut, payload["issuer"], payload["generation"], payload["revoked"], issued)


class _Port:
    def __init__(self, session, role):
        self.session, self.role = session, role

    def before(self):
        return self.session.read(self.role,"before")

    def confirm(self):
        return self.session.read(self.role,"confirm")


def compare(packet, common, descriptor, expected, *, pins, readiness, records, current,
            archive, originals, trust: Trust, origins: tuple[Origin, ...], clock: Clock, _reads=None):
    """Origin order: historical head, current authority, independent revocation."""
    held = r8.prior._hold
    try:
        if type(expected) is not r8.prior.Expected or type(packet) is not bytes:
            return held("HOLD_INPUT")
        if expected.history_state == "UNKNOWN" or p.inspect(packet)["reason"] == "HOLD_ORIGINAL_READBACK_ONLY":
            return held("HOLD_ORIGINAL_READBACK_ONLY")
        session = _Session(trust, origins, current, pins, readiness, clock)
        ports = {role:_Port(session,role) for role in ROLES}
        result = r8.compare(packet, common, descriptor, expected, pins=pins, readiness=readiness,
                            records=records, current=current, archive=archive,
                            originals=originals, _reads=_reads, **ports)
        if result["reason"] != "HOLD_SYNTHETIC_PERSISTED_MATCH_ONLY":
            return result
        _require(session.index == len(ORDER))
        return held("HOLD_SYNTHETIC_SIGNED_INPUTS_ONLY")
    except Exception:
        return held("HOLD_SIGNED_ORIGIN")
