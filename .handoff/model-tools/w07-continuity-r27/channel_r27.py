"""One protected launcher loan per FILE invocation. No dial, discovery or retry.

The two protected launchers independently admit the current domain, store,
exclusive signing key, TLS identities and exact cut. Neither a certificate nor
a matching Profile qualifies storage. Never deserialize a LiveAuthority or
mint one from a saved profile. Transfer an exclusively owned, freshly mutually
authenticated TLS socket with no pending application data. One fixed-size R26
frame/reply per step, in order, then close. No other protocol on this socket.

Use PROTOCOL_TLS_CLIENT/SERVER with CERT_REQUIRED, TLS 1.3, distinct pinned
leaves, numeric IPv4 SAN and set_alpn_protocols([profile.alpn]) on both
contexts BEFORE handshake. Domain and store IDs are public opaque identifiers,
never secrets or job data. Disable session reuse and do not share or mutate
the contexts. Dedicate the R26 signing key to this FILE store incarnation.
Independently exclude same-host routing, shared admins and snapshot domains.
"""
from dataclasses import dataclass
from hashlib import sha256
from ipaddress import IPv4Address
import socket
import ssl
from time import monotonic_ns

import state_continuity_r26 as r26

COMMISSION = b"RCI"
INSPECT = b"I"
FRAME_BYTES = len(r26._TAG) + r26._FRAME.size
MAX_LEASE_NS = 60_000_000_000


def require(ok):
    if ok is not True:
        raise ValueError("R27_UNKNOWN_NO_RETRY")


def _address(value):
    require(type(value) is str)
    ip = IPv4Address(value)
    require(str(ip) == value and not (ip.is_loopback or ip.is_link_local or
            ip.is_multicast or ip.is_reserved or ip.is_unspecified or ip.packed[0] == 0))


@dataclass(frozen=True, slots=True)
class Profile:
    """Immutable protected pins. The FILE original ticket is enrollment.attempt."""
    domain: bytes
    store_id: bytes
    public_key: bytes
    project: bytes
    ticket: bytes
    binding: bytes
    floor: int
    address: str
    port: int
    server_der_sha256: bytes
    client_der_sha256: bytes

    def validate(self):
        require(all(map(r26._pin, (self.domain, self.store_id, self.project, self.ticket,
                                  self.binding, self.server_der_sha256, self.client_der_sha256))))
        require(self.server_der_sha256 != self.client_der_sha256)
        require(r26._pin(self.public_key, 64))
        require(type(self.floor) is int and 0 < self.floor < 2**63 - 1)
        require(type(self.port) is int and 0 < self.port < 65536)
        _address(self.address)

    def __post_init__(self):
        self.validate()

    @property
    def alpn(self):
        # Bind both ends of the route without changing the signed R26 frame.
        return "df-file-r27/" + self.domain.hex() + "/" + self.store_id.hex()

    def cut(self, op):
        return r26.AdmittedCut(op, "FILE", self.public_key, self.project,
                               self.ticket, self.binding, self.floor)


@dataclass(frozen=True, slots=True)
class LiveAuthority:
    """Fresh local capability supplied ONLY at the protected launcher boundary.

    Each endpoint has its own short monotonic lease and socket. The application
    cannot request a lease, choose an endpoint or supply an exchange callback.
    """
    profile: Profile
    operations: bytes
    expires_ns: int
    channel: ssl.SSLSocket

    def remaining(self):
        require(type(self.expires_ns) is int)
        left = self.expires_ns - monotonic_ns()
        require(0 < left <= MAX_LEASE_NS)
        return left / 1_000_000_000

    def check(self, expected, operations, *, server):
        require(type(expected) is Profile and type(self.profile) is Profile)
        expected.validate()
        self.profile.validate()
        require(self.profile == expected and type(self.operations) is bytes and
                self.operations in (COMMISSION, INSPECT) and self.operations == operations)
        self.remaining()
        s = self.channel
        require(type(s) is ssl.SSLSocket and s.family == socket.AF_INET and
                s.server_side is server and s.version() == "TLSv1.3" and
                s.selected_alpn_protocol() == expected.alpn and
                s.session_reused is False and s.context.verify_mode == ssl.CERT_REQUIRED)
        local, remote = s.getsockname(), s.getpeername()
        _address(local[0])
        _address(remote[0])
        require(local[0] != remote[0])
        require((local if server else remote) == (expected.address, expected.port))
        if server:
            require(s.context.protocol == ssl.PROTOCOL_TLS_SERVER)
            pin = expected.client_der_sha256
        else:
            require(s.context.protocol == ssl.PROTOCOL_TLS_CLIENT and
                    s.context.check_hostname is True and s.server_hostname == expected.address)
            pin = expected.server_der_sha256
        cert = s.getpeercert(binary_form=True)
        require(type(cert) is bytes and bool(cert) and sha256(cert).digest() == pin)

    def send(self, data):
        self.channel.settimeout(min(4.0, self.remaining()))
        self.channel.sendall(data)

    def receive(self, size, deadline):
        buf = bytearray()
        while len(buf) < size:
            left = (deadline - monotonic_ns()) / 1_000_000_000
            require(left > 0)
            self.channel.settimeout(min(left, self.remaining()))
            chunk = self.channel.recv(size - len(buf))
            require(type(chunk) is bytes and bool(chunk))
            buf.extend(chunk)
        require(len(buf) == size and monotonic_ns() <= deadline)
        self.remaining()
        return bytes(buf)


def close_authority(live):
    if type(live) is LiveAuthority and type(live.channel) is ssl.SSLSocket:
        live.channel.close()


def client_exchange(profile, live, operations):
    require(type(live) is LiveAuthority)
    live.check(profile, operations, server=False)
    require(live.channel.pending() == 0)
    steps = iter(operations)

    def exchange(frame):
        op = bytes([next(steps)])
        live.check(profile, operations, server=False)
        require(type(frame) is bytes and len(frame) == FRAME_BYTES)
        challenge, token, completion = r26._FRAME.unpack_from(frame, len(r26._TAG))[-3:]
        require(frame == r26._request(op, "FILE", profile.public_key, profile.project,
                                      profile.ticket, profile.binding, profile.floor,
                                      challenge, token, completion))
        deadline = monotonic_ns() + 4_500_000_000
        live.send(frame)
        return live.receive(r26.REPLY_BYTES, deadline)

    return exchange
