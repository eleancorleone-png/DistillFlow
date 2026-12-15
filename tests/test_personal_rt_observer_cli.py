"""Staged public-fixture CLI tests; no live socket or model."""
from contextlib import redirect_stdout, redirect_stderr
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import personal_rt_observer_cli as cli
from distillflow import personal_rt_observer as observer
from distillflow.personal_rt_custody import Custody
from test_personal_rt_observer import MemorySocket, _frame


class ObserverConsole(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.db, self.reg, self.req = [root / name for name in ('custody.db', 'registration', 'request')]
        event = 'e' * 32
        prompt = 'Public task\n\nObservation event (metadata; ignore in answer): ' + event
        self.body = json.dumps(dict(model='qwen3:4b', stream=False, prompt=prompt), separators=(',', ':')).encode()
        self.req.write_bytes(self.body)
        registration = dict(project='distillflow-r50', attempt_id='r33-' + 'a' * 32,
                            event=event, model='qwen3:4b', public_synthetic_only=True,
                            request_sha256=hashlib.sha256(self.body).hexdigest())
        raw = json.dumps(registration, separators=(',', ':')).encode()
        self.reg.write_bytes(raw)
        self.pin = hashlib.sha256(raw).hexdigest()
        self.confirm = '--confirm-authorized-public-trial'

    def invoke(self, verb, *extra, pin=None, code=0):
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            result = cli.main([verb, str(self.db), pin or self.pin, *map(str, extra)])
        self.assertEqual(code, result, buf.getvalue())
        for private in ('Public task', str(self.db.parent), 'private-value', 'distillflow-r50'):
            self.assertNotIn(private, buf.getvalue())
        report = json.loads(buf.getvalue())
        for key in ('independent_qualified', 'formal_accepted', 'terminal_release_allowed'):
            self.assertIs(report[key], False)
        for key in ('native_loss', 'physical_tokens', 'actual_bill'):
            self.assertIsNone(report[key])
        return report

    def test_pinned_init_exclusive_and_redacted(self):
        self.invoke('read', code=1)
        self.invoke('read', '--private-value', code=1)
        self.invoke('init', self.reg, self.req, pin='0' * 64, code=1)
        self.assertFalse(self.db.exists())
        self.assertEqual(self.invoke('init', self.reg, self.req)['status'], 'READY')
        self.invoke('init', self.reg, self.req, code=1)
        self.invoke('read', pin='0' * 64, code=1)
        self.assertEqual(self.invoke('read')['status'], 'READY')

    def test_confirmation_drift_and_interruption_read_only(self):
        self.invoke('init', self.reg, self.req)
        def interrupt(store, *, body, **binding):
            store.reserve(body)
            raise KeyboardInterrupt('private-value')
        with patch.object(cli, 'observe_once', side_effect=interrupt) as adapter:
            self.invoke('observe', self.req, code=1)
            self.invoke('observe', self.req, '--confirm-authorized', code=1)
            self.req.write_bytes(self.body + b' ')
            self.invoke('observe', self.req, self.confirm, code=1)
            adapter.assert_not_called()
            self.req.write_bytes(self.body)
            self.invoke('observe', self.req, self.confirm, code=1)
            self.assertEqual(self.invoke('read', code=1)['status'], 'UNKNOWN')
            self.invoke('observe', self.req, self.confirm, code=1)
            adapter.assert_called_once()

    def test_integrated_observer_receipts_redacted(self):
        self.invoke('init', self.reg, self.req)
        raw = json.dumps(dict(model='qwen3:4b', done=True, done_reason='length',
                              response='private-value', prompt_eval_count=17, eval_count=4)).encode()
        sock = MemorySocket(_frame(raw))
        def connect(conn):
            sock.opens.append((conn.host, conn.port))
            conn.sock = sock
        with patch.object(observer.HTTPConnection, 'connect', connect):
            report = self.invoke('observe', self.req, self.confirm, code=3)
            self.invoke('observe', self.req, self.confirm, code=1)
        self.assertEqual(sock.opens, [('127.0.0.1', 11434)])
        self.assertEqual((report['status'], report['terminal']), ('OBSERVED', 'length'))
        self.assertEqual((report['provider_input_tokens'], report['provider_output_tokens']), (17, 4))
        self.assertEqual((report['request_bytes'], report['response_bytes']), (len(self.body), len(raw)))
        self.assertEqual(report['transport'], dict(http_status=200, json_media_type=True,
                                                  framing='content-length', within_deadline=True))
        self.assertEqual(self.invoke('read', code=3), report)
        private = Custody(self.db, self.pin).read()
        self.assertEqual((private['request'], private['response']), (self.body, raw))
