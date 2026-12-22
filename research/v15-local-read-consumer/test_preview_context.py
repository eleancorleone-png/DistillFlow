"""Admission and context rendering using the public host177 witness fixture."""
import json
import unittest

from preview_context import FIXED_PREFIX, Hold, Selection, prepare

from hashlib import sha256

BODY = dict(status="LOCAL_PREVIEW_ONLY",current="REVISION",draft_status="UNSENT",
    intent=[dict(role="goal",text="Count synthetic lantern tags."),
            dict(role="confirmed",text="Keep the north stack first."),
            dict(role="confirmed",text="Keep the west stack last.")])
NATIVE_BODY_SHA="1960d3c101838859f845ba59ecce2bece29da94ac7ff3a169789e729f8f64834"


def raw(data):
    return json.dumps(data,sort_keys=True,ensure_ascii=False,allow_nan=False,
                      separators=(",",":")).encode("utf-8")+b"\n"


def pin(binary,project="a"*64,revision="b"*64,**kw):
    return Selection(project,revision,sha256(binary).hexdigest(),**kw)


def prepare_raw(binary):
    source=pin(binary)
    return prepare(selected=source,observed=source,raw=binary)


class PreviewContext(unittest.TestCase):
    def test_known_native_output_contract(self):
        binary=raw(BODY)
        self.assertEqual(sha256(binary).hexdigest(),NATIVE_BODY_SHA)
        out=prepare_raw(binary)
        self.assertEqual(out.project_context_utf8,binary)
        self.assertEqual(out.prefix_utf8,FIXED_PREFIX)
        self.assertNotIn(out.project_pin.encode(),out.project_context_utf8)

    def test_same_preview_does_not_identify_revision(self):
        binary=raw(BODY)
        with self.assertRaisesRegex(Hold,"^HOLD_REVISION$"):
            prepare(selected=pin(binary),observed=pin(binary,revision="c"*64),raw=binary)

    def test_other_project_refused_even_when_same_bytes(self):
        binary=raw(BODY)
        with self.assertRaisesRegex(Hold,"^HOLD_PROJECT$"):
            prepare(selected=pin(binary),observed=pin(binary,project="c"*64),raw=binary)

    def test_other_origin_refused(self):
        binary=raw(BODY)
        with self.assertRaisesRegex(Hold,"^HOLD_ORIGIN$"):
            prepare(selected=pin(binary),observed=pin(binary,origin="different"),raw=binary)

    def test_altered_body_refused_before_shape_check(self):
        binary=raw(BODY)
        with self.assertRaisesRegex(Hold,"^HOLD_BODY$"):
            prepare(selected=pin(binary),observed=pin(binary),raw=binary.replace(b"lantern",b"pastry "))

    def test_hidden_or_unconfirmed_fields_are_not_project_context(self):
        variants=[dict(BODY,private_path="a"),dict(BODY,intent=[BODY["intent"][0],
                    dict(role="inference",text="Never insert this.")])]
        for variant in variants:
            with self.subTest(variant=tuple(variant)),self.assertRaisesRegex(Hold,"^HOLD_MALFORMED$"):
                prepare_raw(raw(variant))

    def test_non_preview_state_is_blocked(self):
        with self.assertRaisesRegex(Hold,"^HOLD_STATE$"):
            prepare_raw(raw(dict(BODY,draft_status="SENT")))

    def test_double_key_refused_even_with_valid_hash(self):
        binary=raw(BODY).replace(b'{"current":',b'{"current":"ORIGINAL","current":',1)
        with self.assertRaisesRegex(Hold,"^HOLD_MALFORMED$"):
            prepare_raw(binary)

    def test_spacing_and_large_inputs_refused(self):
        binary=raw(BODY)
        with self.assertRaisesRegex(Hold,"^HOLD_NONCANONICAL$"):
            prepare_raw(binary+b" ")
        with self.assertRaisesRegex(Hold,"^HOLD_MALFORMED$"):
            prepare_raw(binary+b" "*8192)

    def test_edited_requirement_keeps_prefix_bytes_exact(self):
        changed=dict(BODY,intent=[*BODY["intent"][:2],dict(role="confirmed",text="西侧最后。")])
        first=prepare_raw(raw(BODY))
        second=prepare(selected=pin(raw(changed),revision="c"*64),
                       observed=pin(raw(changed),revision="c"*64),raw=raw(changed))
        self.assertEqual(first.prefix_utf8,second.prefix_utf8)
        self.assertNotEqual(first.project_context_utf8,second.project_context_utf8)
        self.assertIn("西侧最后。".encode(),second.project_context_utf8)


if __name__ == "__main__":
    unittest.main()
