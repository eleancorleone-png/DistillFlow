"""Exercise the public SDK with newly created local files on Windows."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch
import uuid

import distillflow
from distillflow import FileInstallation, FileMode, FilePersonal, FilePersonalError
from distillflow.contracts import Command
from distillflow.state import FixtureAuthority, Session, State, StateError


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Package(unittest.TestCase):
    def test_approved_engine_bytes(self):
        engine = Path(distillflow.__file__).with_name('_file_personal_r30.py')
        self.assertEqual(sha(engine.read_bytes()),
                         'df5c19bee38690cb444c5b65d46e9a7bc4d46d777b2608b4f622713b217e6121')

    def test_lazy_native_import(self):
        with patch('distillflow.file_personal.os.name', 'posix'):
            with self.assertRaisesRegex(FilePersonalError, 'WINDOWS_REQUIRED'):
                FilePersonal.initialize('unused', principal_id='owner', project_id='project')


@unittest.skipUnless(os.name == 'nt', 'Windows FILE Personal')
class Personal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / 'personal.p30db'
        self.scope = dict(project_id='project-A', principal_id='local-user')
        self.files = FilePersonal.initialize(self.db, **self.scope)
        self.pin = self.files.installation
        self.source = self.root / 'new binary 一.bin'
        self.data = bytes(range(256)) * 513 + secrets.token_bytes(47) + b'\x00\xff'
        self.source.write_bytes(self.data)

    def approve(self, files=None):
        return (files or self.files).approve_new(self.source, sha256=sha(self.data),
                                                 length=len(self.data))

    def reopen(self, mode=FileMode.CURRENT):
        pin = FileInstallation(**json.loads(json.dumps(asdict(self.pin))))
        return FilePersonal(pin, mode=mode, **self.scope)

    def project(self):
        authority = FixtureAuthority()
        session = Session(**self.scope)
        authority.set_grant(session, read=True, write=True, export=True)
        state = State(self.root / 'state.db', authority, create=True)
        self.addCleanup(state.close)
        state.create_project(session)
        return state, session

    def verify(self, proof, task):
        receipt = proof['receipt']
        self.assertEqual(proof['status'], 'DELIVERED')
        self.assertIs(proof['measurement_qualified'], False)
        self.assertEqual(proof['coverage'], 'UNKNOWN')
        self.assertIsNone(proof['LogBuffersLost'])
        self.assertEqual(receipt, dict(version='DistillFlow.Personal/30.1', task=task,
            project=self.pin.project, store=self.pin.store, state='DELIVERED',
            expected_sha256=sha(self.data), actual_sha256=sha(self.data),
            expected_bytes=len(self.data), actual_bytes=len(self.data),
            reservation=receipt['reservation']))
        self.assertRegex(receipt['reservation'], r'^[0-9a-f]{64}$')
        body = json.dumps(receipt, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(proof['receipt_sha256'], sha(body))
        self.assertEqual(self.reopen().read(proof), self.data)

    def test_install_bound_delivery_and_complete_read_after_removal(self):
        with self.assertRaises(FilePersonalError):
            FilePersonal.initialize(self.db, **self.scope)
        approval = self.approve()
        proof = self.files.deliver(approval)
        self.source.unlink()
        self.verify(proof, approval.task)
        self.assertEqual(self.reopen().reconcile(approval.task), proof)
        forged = dict(proof, receipt=dict(proof['receipt'], actual_bytes=1))
        with self.assertRaisesRegex(FilePersonalError, 'MISMATCH'):
            self.files.read(forged)

    def test_empty_file(self):
        self.data = b''
        self.source.write_bytes(self.data)
        approval = self.approve()
        proof = self.files.deliver(approval)
        self.source.unlink()
        self.verify(proof, approval.task)

    def test_scope_pin_continuity_and_recovery(self):
        approval = self.approve()
        for scope in (dict(self.scope, principal_id='wrong'), dict(self.scope, project_id='wrong')):
            with self.assertRaises(FilePersonalError):
                FilePersonal(self.pin, **scope, mode=FileMode.CURRENT)
            with self.assertRaisesRegex(FilePersonalError, 'STORE_IDENTITY'):
                FilePersonal(replace(self.pin, **scope), **scope, mode=FileMode.CURRENT)
        for mode in (True, 'CURRENT', None, FixtureAuthority()):
            with self.assertRaises(FilePersonalError):
                FilePersonal(self.pin, **self.scope, mode=mode)
        other = self.root / 'other.p30db'
        other.write_bytes(self.db.read_bytes())
        with self.assertRaisesRegex(FilePersonalError, 'STORE_FILE'):
            FilePersonal(replace(self.pin, database=str(other)), **self.scope, mode=FileMode.CURRENT)
        proof = self.files.deliver(approval)
        before = self.db.read_bytes()
        recovery = self.reopen(FileMode.RECOVERY)
        self.assertEqual(recovery.read(recovery.reconcile(approval.task)), self.data)
        with self.assertRaisesRegex(FilePersonalError, 'READ_ONLY'):
            self.approve(recovery)
        with self.assertRaisesRegex(FilePersonalError, 'READ_ONLY'):
            recovery.deliver(approval)
        state, session = self.project()
        with self.assertRaisesRegex(FilePersonalError, 'READ_ONLY'):
            state.copy_personal_file(session, recovery, proof, expected_revision=0)
        self.assertEqual(state.revision(session), 0)
        self.assertEqual(self.db.read_bytes(), before)

    def test_old_unknown_no_admission_or_approval_substitution(self):
        before = self.db.read_bytes()
        task = 'p30:' + str(uuid.uuid4())
        unknown = self.files.reconcile(task)
        self.assertEqual(unknown['status'], 'UNKNOWN')
        approval = self.approve()
        for invalid in (unknown, task, FixtureAuthority(), replace(approval, task=task),
                        replace(approval, source=str(self.db)), replace(approval, length=0)):
            with self.assertRaisesRegex(FilePersonalError, 'NO_LIVE_APPROVAL'):
                self.files.deliver(invalid)
        with self.assertRaises(FilePersonalError):
            self.files.read(unknown)
        with self.assertRaises(FilePersonalError):
            self.reopen().deliver(approval)
        self.assertEqual(self.db.read_bytes(), before)

    def test_concurrent_one_shot_and_durable_duplicate(self):
        from distillflow import _file_personal_r30 as engine
        approval = self.approve()
        start = Barrier(6)

        def attempt(_):
            start.wait(timeout=10)
            try:
                return self.files.deliver(approval)['status']
            except FilePersonalError as exc:
                return exc.reason

        with patch.object(engine, 'read_source', wraps=engine.read_source) as read:
            with ThreadPoolExecutor(max_workers=6) as pool:
                results = list(pool.map(attempt, range(6)))
            self.assertCountEqual(results, ['DELIVERED'] + ['NO_LIVE_APPROVAL'] * 5)
            # Force a UUID collision across independent handles. R30 must reject
            # the second admission even with a newly issued operator approval.
            files = self.reopen()
            with patch('uuid.uuid4', return_value=uuid.UUID(approval.task[4:])):
                duplicate = self.approve(files)
            with self.assertRaisesRegex(FilePersonalError, 'TASK_EXISTS'):
                files.deliver(duplicate)
            self.assertEqual(read.call_count, 1)
        self.verify(files.reconcile(approval.task), approval.task)

    def test_changed_binding_reserved_no_retry(self):
        for bad, reason in [(b'x' * len(self.data), 'HASH_MISMATCH'), (b'', 'LENGTH_MISMATCH')]:
            self.source.write_bytes(self.data)
            approval = self.approve()
            self.source.write_bytes(bad)
            with self.assertRaisesRegex(FilePersonalError, reason):
                self.files.deliver(approval)
            self.source.write_bytes(self.data)
            with self.assertRaisesRegex(FilePersonalError, 'NO_LIVE_APPROVAL'):
                self.files.deliver(approval)
            result = self.reopen().reconcile(approval.task)
            self.assertEqual((result['status'], result['state']), ('HOLD', 'RESERVED'))

    def test_admission_reply_lost_leaves_new_inert(self):
        from distillflow import _file_personal_r30 as engine
        approval = self.approve()
        with patch.object(engine, 'inspect_task', side_effect=OSError('reply lost')):
            with self.assertRaisesRegex(FilePersonalError, 'HOLD'):
                self.files.deliver(approval)
        with self.assertRaisesRegex(FilePersonalError, 'NO_LIVE_APPROVAL'):
            self.files.deliver(approval)
        self.assertEqual(self.reopen().reconcile(approval.task)['status'], 'NEW')

    def test_state_cas_scope_and_explicit_copy_only(self):
        proof = self.files.deliver(self.approve())
        self.source.unlink()
        state, session = self.project()
        with patch.object(self.files, 'read', side_effect=AssertionError('unexpected retrieval')):
            for wrong in (replace(session, principal_id='other'), replace(session, project_id='other')):
                with self.assertRaisesRegex(StateError, 'personal_scope_mismatch'):
                    state.copy_personal_file(wrong, self.files, proof, expected_revision=0)
        self.assertEqual(state.revision(session), 0)
        state.submit(session, Command('1', 'other', session.principal_id, session.project_id,
                         '0', 'put_record', dict(category='memory', id='x', body={})))
        with self.assertRaisesRegex(StateError, 'cas_conflict'):
            state.copy_personal_file(session, self.files, proof, expected_revision=0)
        with self.assertRaisesRegex(StateError, 'unconfirmed'):
            state.reconcile_personal_file(session, self.files, proof, expected_revision=0)
        self.assertEqual(self.files.read(proof), self.data)
        result = state.copy_personal_file(session, self.files, proof, expected_revision=1)
        self.assertEqual(state.read_artifact(session, result['artifact_id']), self.data)
        self.assertEqual(state.export_project(session)['categories']['user_data'], [])
        self.assertEqual(state.revision(session), 2)
        state.authority.set_grant(session, read=True)
        with self.assertRaisesRegex(StateError, 'denied'):
            state.copy_personal_file(session, self.files, proof, expected_revision=1)

    def test_state_commit_lost_reply_read_only_reconciliation_and_exact_replay(self):
        proof = self.files.deliver(self.approve())
        self.source.unlink()
        state, session = self.project()
        original = state.submit

        def interrupt(stage):
            if stage == 'after_commit':
                raise ConnectionError('reply lost')

        with patch.object(state, 'submit', side_effect=lambda s, c: original(s, c, fault=interrupt)):
            with self.assertRaises(ConnectionError):
                state.copy_personal_file(session, self.files, proof, expected_revision=0)
        with patch.object(state, 'submit', side_effect=AssertionError('unexpected submit')):
            result = state.reconcile_personal_file(session, self.reopen(FileMode.RECOVERY),
                                                   proof, expected_revision=0)
            with self.assertRaisesRegex(StateError, 'mismatch'):
                state.reconcile_personal_file(session, self.files, proof, expected_revision=1)
        self.assertEqual(state.copy_personal_file(session, self.files, proof, expected_revision=0), result)
        self.assertEqual(state.read_artifact(session, result['artifact_id']), self.data)
        self.assertEqual(len(state.read_command_history(session)), 1)
        self.assertEqual(state.revision(session), 1)

    def test_larger_than_state_stays_local(self):
        self.data = secrets.token_bytes(1024 * 1024 + 1)
        self.source.write_bytes(self.data)
        proof = self.files.deliver(self.approve())
        self.source.unlink()
        state, session = self.project()
        with self.assertRaisesRegex(StateError, 'size_limit'):
            state.copy_personal_file(session, self.files, proof, expected_revision=0)
        self.assertEqual(state.revision(session), 0)
        self.assertEqual(self.files.read(proof), self.data)

    def test_package_only_process_exit_before_reply(self):
        # Isolated interpreter, copied SDK only. Parent receives the task pin
        # before delivery and never receives the result from the child.
        shutil.copytree(Path(distillflow.__file__).parent, self.root / 'distillflow',
                        ignore=shutil.ignore_patterns('__pycache__'))
        script = """
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
import distillflow as sdk
assert Path(sdk.__file__).parent == Path.cwd() / 'distillflow'
assert 'distillflow._file_personal_r30' not in sys.modules
pin = sdk.FileInstallation(**json.loads(sys.argv[1]))
files = sdk.FilePersonal(pin, principal_id=pin.principal_id, project_id=pin.project_id,
                         mode=sdk.FileMode.CURRENT)
approval = files.approve_new(sys.argv[2], sha256=sys.argv[3], length=int(sys.argv[4]))
Path('task').write_text(approval.task, encoding='ascii')
files.deliver(approval)
os._exit(73)
"""
        result = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', script,
                                 json.dumps(asdict(self.pin)), str(self.source), sha(self.data),
                                 str(len(self.data))], cwd=self.root, timeout=30)
        self.assertEqual(result.returncode, 73)
        task = (self.root / 'task').read_text(encoding='ascii')
        self.source.unlink()
        self.verify(self.reopen().reconcile(task), task)
