"""HTTP transport + custody, exclusively memory socket fixtures, not qualification."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distillflow import personal_rt_observer as rt
from distillflow._ollama import digest, wire
from distillflow.personal_rt_custody import Custody


class MemorySocket:
    def __init__(self, response):
        self.response = response
        self.sent = bytearray()
        self.opens = []

    def dup(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def sendall(self, data):
        self.sent.extend(data)

    def makefile(self, *args):
        return BytesIO(self.response)

    def close(self):
        pass


_JSON = b'Content-Type: application/json\r\n'
_OK = b'HTTP/1.1 200 OK\r\n' + _JSON
_CHUNK = _OK + b'Transfer-Encoding: chunked\r\n\r\n'


def _frame(raw):
    return _OK + b'Content-Length: %d\r\n\r\n' % len(raw) + raw


class TestRTObserver(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.params = dict(project='distillflow-r50', attempt_id='r33-' + 'a' * 32,
                           event='b' * 32)
        self.request = dict(model='qwen3:4b', stream=False,
                            prompt='Public task' + rt._MARK + self.params['event'])
        self.body = wire(self.request)
        self.reg = wire(dict(self.params, model='qwen3:4b', public_synthetic_only=True,
                             request_sha256=digest(self.body)))
        self.answer = dict(model='qwen3:4b', response='OK', done=True, done_reason='stop',
                           prompt_eval_count=11, eval_count=3)
        self.raw = wire(self.answer)

    def _db(self, index=0):
        self.path = self.base / ('evidence%d.sqlite3' % index)
        return Custody.create(self.path, self.reg, digest(self.body))

    def _reopen(self):
        return Custody(self.path, digest(self.reg))

    def _run(self, store, sock, **kwargs):
        def connect(conn):
            sock.opens.append((conn.host, conn.port, self._reopen().read()['status']))
            conn.sock = sock
        args = dict(self.params, body=self.body)
        args.update(kwargs)
        with patch.object(rt.HTTPConnection, 'connect', connect):
            return rt.observe_once(store, **args)

    def test_exact_transport_and_reopen(self):
        limited = wire(dict(self.answer, done_reason='length'))
        chunk = _CHUNK + b'%x\r\n' % len(limited) + limited + b'\r\n0\r\n\r\n'
        for i, (frame, raw, reason) in enumerate(((_frame(self.raw), self.raw, 'stop'),
                                                (chunk, limited, 'length'))):
            sock = MemorySocket(frame)
            self.assertEqual(self._run(self._db(i), sock), raw)
            head, body = bytes(sock.sent).split(b'\r\n\r\n', 1)
            self.assertTrue(head.startswith(b'POST /api/generate HTTP/1.1\r\n'))
            self.assertEqual(body, self.body)
            row = self._reopen().read()
            self.assertEqual((row['terminal'], row['response']), (reason, raw))
            self.assertEqual(row['transport'], dict(http_status=200, json_media_type=True,
                                                    framing='chunked' if i else 'content-length',
                                                    within_deadline=True))
            with self.assertRaises(rt.ObserverError):
                self._run(self._reopen(), sock)
            self.assertEqual(sock.opens, [('127.0.0.1', 11434, 'UNKNOWN')])

    def test_wrong_scope_or_body_never_connects(self):
        db = self._db()
        sock = MemorySocket(_frame(self.raw))
        for change in (dict(project='other'), dict(attempt_id='r33-'+'f'*32),
                       dict(event='c'*32), dict(body=self.body+b' ')):
            with self.assertRaises(rt.ObserverError):
                self._run(db, sock, **change)
        self.assertFalse(sock.opens)
        self.assertEqual(self._reopen().read()['status'], 'READY')
        for change in (dict(stream=True), dict(model='other:1'), dict(prompt='wrong event')):
            body = wire(dict(self.request, **change))
            reg = wire(dict(self.params, public_synthetic_only=True, model='qwen3:4b',
                            request_sha256=digest(body)))
            with self.assertRaises(rt.ObserverError):
                rt.validate_request(reg, **self.params, body=body)

    def test_bad_responses_spent_not_retried(self):
        raw = self.raw
        chunk = _CHUNK + b'%x\r\n' % len(raw) + raw + b'\r\n0\r\n'
        bad_usage = wire(dict(self.answer, eval_count=True))
        for i, data in enumerate((_frame(raw).replace(b'200 OK', b'307 Redirect'),
                                  _OK+b'\r\n'+raw, _frame(raw)[:-1], chunk,
                                  _frame(raw).replace(_JSON, _JSON + b'Content-Encoding: gzip\r\n'),
                                  _frame(bad_usage), _frame(wire(dict(self.answer, done=False))),
                                  _frame(wire(dict(self.answer, model='other:1'))))):
            sock = MemorySocket(data)
            with self.assertRaises(rt.ObserverError):
                self._run(self._db(i), sock)
            saved = self._reopen().read()
            self.assertEqual(saved['status'], 'UNKNOWN')
            if data == _frame(bad_usage):
                self.assertEqual(saved['response'], bad_usage)
                self.assertEqual(saved['transport']['http_status'], 200)
            if i == 0:
                self.assertEqual(saved['transport']['http_status'], 307)
            if i in (1, 2, 3, 4):
                self.assertIsNone(saved['transport'])
            with self.assertRaises(rt.ObserverError):
                self._run(self._reopen(), sock)
            self.assertEqual(len(sock.opens), 1)
