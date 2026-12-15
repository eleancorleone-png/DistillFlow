from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from distillflow.file_personal import FileInstallation, FileMode, FilePersonal, FilePersonalError, _project
from distillflow.state import FixtureAuthority, Session, State, StateError


class PersonalStateGrantOrder(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.auth = FixtureAuthority()
        self.session = Session('owner', 'project')
        self.auth.set_grant(self.session, read=True, write=True)
        self.state = State(Path(root) / 'state.db', self.auth, create=True)
        self.addCleanup(self.state.close)
        self.state.create_project(self.session)

    def assert_denied_before_custody(self, method, *, read=False, write=False):
        self.auth.set_grant(self.session, read=read, write=write)
        files = object.__new__(FilePersonal)
        files._pin = FileInstallation('unused', 'owner', 'project', 'unused', 'unused')
        with patch.object(State, '_personal_artifact',
                          side_effect=AssertionError('custody called without State grant')) as encounter:
            with self.assertRaisesRegex(StateError, '^denied$'):
                method(self.session, files, None, expected_revision=0)
            encounter.assert_not_called()

    def test_copy_requires_read_before_custody(self):
        self.assert_denied_before_custody(self.state.copy_personal_file, write=True)

    def test_copy_requires_write_before_custody(self):
        self.assert_denied_before_custody(self.state.copy_personal_file, read=True)

    def test_reconcile_requires_read_before_custody(self):
        self.assert_denied_before_custody(self.state.reconcile_personal_file, write=True)

    def test_copy_requires_current_before_custody(self):
        files = object.__new__(FilePersonal)
        files._pin = FileInstallation('unused', 'owner', 'project', 'unused', 'unused')
        files._mode = FileMode.RECOVERY
        with patch.object(FilePersonal, 'read',
                          side_effect=AssertionError('custody read despite recovery mode')) as read:
            with self.assertRaisesRegex(FilePersonalError, 'RECOVERY_READ_ONLY'):
                self.state.copy_personal_file(self.session, files, {}, expected_revision=0)
            read.assert_not_called()

    def test_reconcile_in_recovery_may_read_with_read_only_grant(self):
        self.auth.set_grant(self.session, read=True)
        files = object.__new__(FilePersonal)
        files._pin = FileInstallation('unused', 'owner', 'project', 'unused', 'unused')
        files._mode = FileMode.RECOVERY
        with patch.object(FilePersonal, 'read', return_value=b'ordinary custody bytes') as read:
            with self.assertRaisesRegex(StateError, 'personal_copy_unconfirmed'):
                self.state.reconcile_personal_file(self.session, files,
                    {'receipt_sha256': 'f' * 64}, expected_revision=0)
            read.assert_called_once()

    def test_scope_accepts_unicode_scalar_but_rejects_surrogate_aliases(self):
        scalar = chr(0x1f600)
        pair = chr(0xd83d) + chr(0xde00)
        self.assertTrue(_project(scalar, scalar, scalar).startswith('p30:'))
        for fields in ((pair, scalar, scalar), (scalar, pair, scalar), (scalar, scalar, pair)):
            with self.subTest(index=fields.index(pair)):
                with self.assertRaisesRegex(FilePersonalError, 'INVALID_SCOPE'):
                    _project(*fields)
