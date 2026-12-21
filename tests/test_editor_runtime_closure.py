import hashlib
import json
import unittest

from distillflow.editor_runtime_closure import _LEAVES, verify_editor_runtime_closure


class EditorRuntimeClosureTests(unittest.TestCase):
    def setUp(self):
        self.src = "a"*40
        self.member = {name: ("# synthetic, never executed "+name).encode() for name in _LEAVES}
        self.doc = dict(schema="DF-EDITOR-RUNTIME-CLOSURE/1",source_commit=self.src,
                        files={name:hashlib.sha256(raw).hexdigest() for name,raw in self.member.items()})
        self.raw = json.dumps(self.doc,sort_keys=True).encode()
        self.pin = hashlib.sha256(self.raw).hexdigest()

    def verify(self, **kw):
        params = dict(manifest=self.raw,expected_manifest_sha256=self.pin,source_commit=self.src,
                      members=self.member)
        return verify_editor_runtime_closure(**(params|kw))

    def test_exact_synthetic_closure(self):
        self.assertEqual(self.verify(),"EDITOR_RUNTIME_CLOSURE_MATCH")

    def test_wrong_origin_and_payload_inventory_remain_held(self):
        name = next(iter(_LEAVES))
        for changes in (dict(source_commit="e"*40),dict(expected_manifest_sha256="3"*64),
            dict(members={k:v for k,v in self.member.items() if k!=name}),
            dict(members=self.member|{name:b"not the verified member"}),
            dict(members=self.member|{"installed_read_launcher.py":b"scripted witness"}),
            dict(members=self.member|{"../production_owned_stdio.py":b"forged"})):
            self.assertEqual(self.verify(**changes),"HOLD")

    def test_invalid_fixed_manifest_shape_still_held(self):
        # Even a digest known to the caller does not make an ambiguous manifest valid.
        raw = self.raw[:1]+b'"schema":"DF-EDITOR-RUNTIME-CLOSURE/1",'+self.raw[1:]
        self.assertEqual(self.verify(manifest=raw,expected_manifest_sha256=hashlib.sha256(raw).hexdigest()),"HOLD")
