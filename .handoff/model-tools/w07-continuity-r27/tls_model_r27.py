"""TEST ONLY. Fragmented in-memory TLS boundary model. No sockets or credentials."""
from hashlib import sha256
from queue import Queue
import socket
import ssl
from threading import Thread
from time import monotonic_ns
from types import SimpleNamespace

import channel_r27 as channel
import witness_r27 as witness
from file_model_r27 import pin

SERVER, CLIENT = b"synthetic server", b"synthetic client"
ADDRESS = ("192.0.2.18", 8643)
SOURCE = ("192.0.2.31", 52142)


def policy(cfg):
    return channel.Profile(pin(21), pin(22), cfg.public_key, *cfg.scope(), *ADDRESS,
                           sha256(SERVER).digest(), sha256(CLIENT).digest())


def loan(profile, operations, endpoint):
    if type(endpoint) is Endpoint:
        endpoint.alpn = profile.alpn
    return channel.LiveAuthority(profile, operations, monotonic_ns() + 30_000_000_000, endpoint)


class Endpoint:
    family = socket.AF_INET
    session_reused = False
    server_hostname = ADDRESS[0]
    closed = False

    def __init__(self, server=False):
        self.server_side = server
        self.context = SimpleNamespace(verify_mode=ssl.CERT_REQUIRED, check_hostname=True,
            protocol=ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
        self.cert = CLIENT if server else SERVER
        self.local, self.remote = (ADDRESS, SOURCE) if server else (SOURCE, ADDRESS)
        self.inbox = Queue()
        self.fragment = b""
        self.sent = []
        self.filter = lambda data: data
        self.other = None

    def getsockname(self): return self.local
    def getpeername(self): return self.remote
    def getpeercert(self, binary_form): return self.cert if binary_form else None
    def version(self): return "TLSv1.3"
    def pending(self): return len(self.fragment)
    def selected_alpn_protocol(self): return self.alpn

    def settimeout(self, n):
        self.timeout = min(n, 3)

    def sendall(self, data):
        assert not self.closed
        self.sent.append(data)
        payload = self.filter(data)
        if payload is None:
            raise TimeoutError("simulated lost acknowledgement")
        self.other.inbox.put(payload)

    def recv(self, n):
        if not self.fragment:
            self.fragment = self.inbox.get(timeout=self.timeout)
        n = min(n, 17)
        result, self.fragment = self.fragment[:n], self.fragment[n:]
        return result

    def close(self):
        if not self.closed and self.other is not None:
            self.other.inbox.put(b"")
        self.closed = True


# Patch only the exact SSL socket type at the model boundary, never the
# admission logic, R26 frame processing or signature checks.
SSL_MODEL = SimpleNamespace(SSLSocket=Endpoint, CERT_REQUIRED=ssl.CERT_REQUIRED,
                            PROTOCOL_TLS_CLIENT=ssl.PROTOCOL_TLS_CLIENT,
                            PROTOCOL_TLS_SERVER=ssl.PROTOCOL_TLS_SERVER)


class Session:
    def __init__(self, profile, path, sign, operations=channel.COMMISSION):
        self.profile, self.path, self.sign = profile, path, sign
        self.client, self.server = Endpoint(), Endpoint(True)
        self.client.other, self.server.other = self.server, self.client
        self.live = loan(profile, operations, self.client)
        self.admission = loan(profile, operations, self.server)
        self.error = None
        self.worker = Thread(target=self.run, daemon=True)

    def run(self):
        try:
            witness.serve(profile=self.profile, path=self.path, sign=self.sign, live=self.admission)
        except Exception as exc:
            self.error = exc

    def __enter__(self):
        self.worker.start()
        return self

    def __exit__(self, *exc):
        self.client.close()
        self.worker.join(5)
        assert not self.worker.is_alive() and self.server.closed

    @property
    def ops(self):
        return b"".join(x[len(channel.r26._TAG):][:1] for x in self.client.sent)
