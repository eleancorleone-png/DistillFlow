from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from distillflow import local_verify_result as installed
from distillflow.local_custody_reopen import verify_reopened_evidence, verify_retained_version
from distillflow.state import canonical, digest


def encode(value):
    return canonical(value) + b"\n"


class CustodyReopenTests(unittest.TestCase):
    def setUp(self):
        self.project = "f39dcb53-4032-4422-b401-06f55027142a"
        self.bind = "b" * 64
        self.reopen = dict(status="LOCAL_FOLDER_SELECTION_V1", project_id=self.project,
                           binding_sha256=self.bind, current="REVISION", nonce="1" * 32)
        self.calls = []
        self.open_calls = 0
        body = dict(status="LOCAL_PREVIEW_ONLY", current="REVISION",
                    intent=[{"role":"goal","text":"Read the blue cards."},
                            {"role":"confirmed","text":"Keep their order."}])
        self.reserve = dict(project_id=self.project, binding=self.bind,
                            current="REVISION", occurrence="a" * 32,
                            expected_body_sha256=digest(encode(body)))
        self.request = encode(dict(jsonrpc="2.0", id=8, method="tools/call",
                                   params={"name":"local_confirmed_intent_preview","arguments":{}}))
        self.response = encode(dict(jsonrpc="2.0", id=8, result={
            "isError":False, "content":[{"type":"text","text":canonical(body).decode()}]}))
        self.pin = dict(project_id=self.project, binding=self.bind, current="REVISION",
                        occurrence="a" * 32, key="synthetic/test", version="example-version",
                        version_sha256=digest(b"example-version"))
        self.pack()

    def pack(self, **override):
        before = encode(self.reserve)
        seal = dict(occurrence=self.reserve["occurrence"], terminal="CLEAN",
                    reserve_sha256=digest(before), request_sha256=digest(self.request),
                    response_sha256=digest(self.response), sender_exit=0, responder_exit=0)
        seal.update(override)
        self.raw = encode([x.decode() for x in (before, self.request, self.response, encode(seal))])
        self.pin.update(size=len(self.raw), sha256=digest(self.raw))

    def open_current(self):
        self.open_calls += 1
        return self.reopen

    def get(self, key, version):
        self.calls.append((key, version))
        return version, self.raw

    def verify(self, **kw):
        args = dict(pin=self.pin, reserve=self.reserve, open_current=self.open_current,
                    get_exact_version=self.get)
        args.update(kw)
        return verify_reopened_evidence(**args)

    def test_fresh_reader_after_writer_exit_requires_exact_unchanged_version(self):
        # Separate transport effects from authorization: these bytes are wholly
        # synthetic, the child receives no project path and emits only a verdict.
        writer = subprocess.run([sys.executable, "-I", "-B", "-S", "-c",
                                 "import sys; sys.stdout.buffer.write(bytes.fromhex(sys.argv[1]))",
                                 self.raw.hex()], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=5)
        self.assertEqual((writer.returncode, writer.stderr, writer.stdout), (0, b"", self.raw))
        code = (
            "import json,sys; sys.path.insert(0,sys.argv[1]); "
            "from distillflow.local_custody_reopen import verify_retained_version; "
            "x=json.loads(sys.stdin.buffer.read(65536)); "
            "x['raw']=bytes.fromhex(x['raw']); "
            "print(verify_retained_version(**x))"
        )
        root = str(Path(__file__).resolve().parents[1])
        fields = dict(pin=self.pin, reserve=self.reserve,
                      version=self.pin["version"], raw=writer.stdout.hex())
        for override, expected in (
            ({}, b"LOCAL_RETAINED_VERSION_MATCH"),
            ({"version": "different-version"}, b"UNKNOWN"),
            ({"raw": writer.stdout[:-1].hex()}, b"UNKNOWN"),
            ({"raw": (b"?" + writer.stdout[1:]).hex()}, b"UNKNOWN"),
            ({"version": None}, b"UNKNOWN"),
            ({"pin": self.pin | {"occurrence": "f"*32}}, b"UNKNOWN"),
        ):
            with self.subTest(override=sorted(override)):
                reader = subprocess.run([sys.executable,"-I","-B","-S","-c",code,root],
                                        input=canonical(fields|override), stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, timeout=5)
                self.assertEqual((reader.returncode,reader.stderr,reader.stdout.strip()),
                                 (0,b"",expected))
        self.assertEqual((self.open_calls,self.calls), (0,[]))

    def test_retained_verification_does_not_substitute_for_reopen(self):
        self.assertEqual(verify_retained_version(pin=self.pin,reserve=self.reserve,
                         version=self.pin["version"],raw=self.raw),"LOCAL_RETAINED_VERSION_MATCH")
        self.reopen["current"] = "ORIGINAL"
        self.assertEqual(self.verify(), "UNKNOWN")
        self.assertEqual(self.calls, [])

    def test_exact_once_and_rechecks_current(self):
        self.assertEqual(self.verify(), "LOCAL_EXACT_VERSION_MATCH")
        self.assertEqual(self.calls, [("synthetic/test", "example-version")])
        self.assertEqual(self.open_calls, 2)

    def test_wrong_version_occurrence_or_project_never_fetches(self):
        for change in (dict(version="latest"), dict(occurrence="b"*32),
                       dict(project_id="e39dcb53-4032-4422-b401-06f55027142a")):
            self.assertEqual(self.verify(pin=self.pin | change), "UNKNOWN")
        self.reopen["current"] = "ORIGINAL"
        self.assertEqual(self.verify(), "UNKNOWN")
        self.assertEqual(self.calls, [])

    def test_wrong_returned_version_or_transport_error(self):
        self.assertEqual(self.verify(get_exact_version=lambda *_: ("other", self.raw)), "UNKNOWN")
        def timeout(*_):
            self.calls.append("read")
            raise TimeoutError
        self.assertEqual(self.verify(get_exact_version=timeout), "UNKNOWN")
        self.assertEqual(self.calls, ["read"])

    def test_complete_pair_with_uncertain_or_nonzero_exit_never_verified(self):
        for change in (dict(responder_exit=23), dict(terminal="UNKNOWN"), dict(sender_exit=False)):
            self.pack(**change)
            self.assertEqual(self.verify(), "UNKNOWN")

    def test_mismatched_id_and_added_private_tool_arguments_held(self):
        reply = json.loads(self.response)
        reply["id"] = 49
        self.response = encode(reply)
        self.pack()
        self.assertEqual(self.verify(), "UNKNOWN")
        reply["id"] = 8
        self.response = encode(reply)
        call = json.loads(self.request)
        call["params"]["arguments"] = {"binding": self.bind}
        self.request = encode(call)
        self.pack()
        self.assertEqual(self.verify(), "UNKNOWN")

    def test_version_changed_during_read(self):
        def changes(key, version):
            self.reopen["current"] = "ORIGINAL"
            return self.get(key, version)
        self.assertEqual(self.verify(get_exact_version=changes), "UNKNOWN")
        self.assertEqual(len(self.calls), 1)

    def test_no_native_admission_never_opens_or_fetches(self):
        with (patch.object(installed, "_isolated_windows_entry", return_value=False),
              patch.object(installed, "_open") as op):
            self.assertEqual(installed.verify_private_custody_on_reopen(
                "demo", installed_root="installed", guard=None, pin=self.pin,
                reserve=self.reserve, get_exact_version=self.get), "UNKNOWN")
            op.assert_not_called()
        self.assertEqual(self.calls, [])

    def test_response_limit_includes_newline(self):
        original = self.response
        self.response = b" " * (16384 - len(original)) + original
        self.pack()
        self.assertEqual(self.verify(), "LOCAL_EXACT_VERSION_MATCH")
        self.response = b" " + self.response
        self.pack()
        self.assertEqual(self.verify(), "UNKNOWN")

    def test_actual_reopen_code_uses_private_side_only_and_guard(self):
        guard_events = []
        @contextmanager
        def guard(*args, **kwargs):
            guard_events.append(kwargs)
            yield ("root", installed._BASE | {installed._LEAF}) if "expected_entry_sets" in kwargs else "root"
        state = {"current":"REVISION"}
        record = {"result":{"binding_sha256":self.bind}}
        project = dict(schema=installed._PROJECT_SCHEMA, project_id=self.project, root_binding="root")
        with (patch.object(installed, "_isolated_windows_entry", return_value=True),
              patch.object(installed, "_document", return_value=project),
              patch.object(installed, "_read_current", return_value=(state, {}, {"status":"UNSENT"})),
              patch.object(installed, "_current_snapshot", return_value=state),
              patch.object(installed, "_open_record", return_value=record),
              patch.object(installed, "_line") as public):
            self.assertEqual(installed.verify_private_custody_on_reopen(
                "demo", installed_root="installed", guard=guard, pin=self.pin, reserve=self.reserve,
                get_exact_version=self.get), "LOCAL_EXACT_VERSION_MATCH")
            public.assert_not_called()
        self.assertEqual(len(guard_events), 4)
        self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
