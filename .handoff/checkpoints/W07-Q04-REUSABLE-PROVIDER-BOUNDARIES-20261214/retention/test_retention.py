import json
from pathlib import Path
import subprocess
import sys
import unittest


class Lifecycle(unittest.TestCase):
    def check_cli(self, data, status="HOLD_RECONCILE_NOW_NO_RETRY"):
        raw = data if isinstance(data, bytes) else json.dumps(data).encode()
        p = subprocess.run([sys.executable, "-IB", str(Path(__file__).with_name("retention.py"))],
                           input=raw, capture_output=True, timeout=5)
        self.assertEqual(p.returncode, 79 if status.startswith("HOLD") else 0)
        self.assertEqual(p.stderr, b"")
        self.assertEqual(json.loads(p.stdout), dict(status=status, cleanup_authorized=False,
                         authority_reusable=False, preserve_evidence=True,
                         security_closure="PER_ATTEMPT_NEVER_DEFER"))

    def test_metadata(self):
        for k in ("schema", "interface", "registration_template", "registration_history", "audit_index"):
            d = dict(kind=k, phase="active", versioned_non_authorizing_metadata=True)
            self.check_cli(d, "PIN_VERSIONED_METADATA")
            self.check_cli(dict(d, phase="closeout"), "PIN_HISTORY_REVIEW_ONLY")
            self.check_cli(dict(d, versioned_non_authorizing_metadata=1))

    def test_attempt(self):
        flags = dict(rights_closed=True, same_generation=True, authoritative_terminal=True,
                     archive_readback=True)
        for k in ("lease", "temporary_account", "credential", "workspace", "live_registration"):
            for phase in ("active", "closeout"):
                d = dict(flags, kind=k, phase=phase)
                self.check_cli(d, "SEPARATE_DISPOSITION_REVIEW_ONLY")
                for key in flags:
                    self.check_cli(dict(d, **{key: False}))
        for value in (1, None, "true"):
            self.check_cli(dict(flags, kind="lease", phase="active", rights_closed=value))

    def test_ambiguous(self):
        d = dict(kind="interface", phase="active", versioned_non_authorizing_metadata=True)
        for data in (dict(d, kind="registration"), dict(d, kind="credential"), dict(d, phase="other"),
                     dict(d, unexpected="do_not_echo"), b'{"kind":"lease","kind":"schema",'
                     b'"phase":"active","versioned_non_authorizing_metadata":true}', b'[]',
                     b'\xff', b'{', b' '*2049+json.dumps(d).encode()):
            self.check_cli(data)
