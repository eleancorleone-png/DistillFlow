"""Run python3 -B -S integration.py. Isolated synthetic IPv4 loopback only."""
from hashlib import sha256
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
import socket
import tempfile
import journal
import producer

HOST = "127.0.0.1"
CTX = mp.get_context("spawn")


def require(value, problem):
    if not value:
        raise RuntimeError(problem)


def read_eof(sock, n):
    data = b''
    while len(data) < n:
        part = sock.recv(n - len(data))
        if not part:
            break
        data += part
    require(sock.recv(1) == b'', 'trailing bytes')
    return data


def sender(path, nonce, port, mode):
    req = producer.SyntheticRequest('1', 'DF-PERSONAL-Q01-CANDIDATE-R2', '原文\nQ01-R2')
    packet = producer.envelope(nonce, req)
    try:
        grant = journal.claim(path, nonce, packet)
    except journal.Hold as exc:
        if str(exc) in ('transition_denied:CLAIMED', 'transition_denied:ACKED'):
            raise SystemExit(17)
        raise
    require(grant == 'ONE_FIXTURE_WRITE', 'no grant')
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.settimeout(4)
        client.connect((HOST, port))
        client.sendall(packet)
        client.shutdown(socket.SHUT_WR)
        ack = read_eof(client, 76)
    if not ack:
        raise SystemExit(22)  # unresolved. Deliberately no retry.
    journal.record_observation(path, nonce, packet, ack, clean_eof=True)
    if mode == 'lost_return':
        os._exit(24)  # after commit, before coordinator receives normal return


def run_case(mode):
    with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        path = Path(tmp) / 'attempt.db'
        nonce, packet = journal.initialize(path)
        server.bind((HOST, 0))
        server.listen(2)
        server.settimeout(7)
        replies = []
        accepted = 0
        for phase in ('first', 'restart'):
            p = CTX.Process(target=sender, args=(path, nonce, server.getsockname()[1], mode))
            p.start()
            try:
                if phase == 'first':
                    conn, addr = server.accept()
                    with conn:
                        conn.settimeout(4)
                        accepted += 1
                        require(addr[0] == HOST, 'wrong address')
                        require(journal.readback(path, nonce, packet) == ('CLAIMED', None),
                                'no committed claim at peer')
                        raw = read_eof(conn, 271)
                        require(raw == packet, 'wrong R2 frame')
                        expected = b'DFQ01R2-ACK:' + sha256(raw).hexdigest().encode('ascii')
                        if mode != 'withheld_ack':
                            conn.sendall(expected)
                        conn.shutdown(socket.SHUT_WR)
                p.join(8)
                require(not p.is_alive(), 'worker timeout')
                replies.append(p.exitcode)
            finally:
                if p.is_alive():
                    p.terminate()
                    p.join(3)
            state, ack = journal.readback(path, nonce, packet)
            want = ('CLAIMED', None) if mode == 'withheld_ack' else ('ACKED', expected)
            require((state, ack) == want, 'terminal or original ACK mismatch')
        require(replies == [dict(normal=0, withheld_ack=22, lost_return=24)[mode], 17],
                'unexpected exit status')
        server.setblocking(False)
        try:
            extra, _ = server.accept()
        except BlockingIOError:
            pass
        else:
            extra.close()
            raise RuntimeError('extra connection')
        return dict(mode=mode, attempt=nonce, exits=replies, connections=accepted,
                    replay_connections=0, frame_sha256=sha256(raw).hexdigest(),
                    frame_length=len(raw), frame_eof=True, ack_eof=True,
                    ack_hex=ack.hex() if ack else None, state=state,
                    delivery='hold_unknown' if state=='CLAIMED' else 'fixture_ack_readback')


if __name__ == '__main__':
    files = {n:sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
             for n in ('integration.py','producer.py','contracts.py','journal.py')}
    cases = [run_case(m) for m in ('normal', 'withheld_ack', 'lost_return')]
    require(len({c['attempt'] for c in cases}) == len(cases), 'attempt collision')
    print(json.dumps(dict(task='DF-Q01-JOURNAL-TRANSPORT-R1', host=platform.system(),
        python=platform.python_version(), cases=cases, program_sha256=files,
        protocol='DFQ01R2', synthetic_loopback_actual=True, pid_boundary_only=True,
        provider=False, original_host=False, independent_custody=False,
        real_candidate=False, acceptance=False, passed=True), indent=2))
