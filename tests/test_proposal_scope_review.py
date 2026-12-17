"""Bounded static inputs; real installed cross-platform evidence is separate."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

from distillflow import proposal_scope_review as review
from distillflow._ollama import digest


def proposal(before, after):
    return json.dumps(dict(before=before, after=after), ensure_ascii=False).encode("utf-8")


class StaticScope(unittest.TestCase):
    def test_raw_offsets_preserve_crlf_and_multibyte_inline(self):
        source = "# α\r\ndef été(ç): return ç + 2  # comment\r\n\r\ndef other(): return 13".encode()
        old = "ç + 2".encode()
        new = "ç + 20".encode()
        at = source.index(old)
        doc = review._inspect(source, proposal(old.decode(), new.decode()), "sample.py", "été")
        self.assertEqual(doc["range"], dict(start=at, before_end=at + len(old), after_end=at + len(new)))
        self.assertEqual(doc["proposed_sha256"], digest(source[:at] + new + source[at + len(old):]))
        self.assertIn("# comment", doc["diff"])
        self.assertEqual(doc["execution"], "NOT_RUN")
        self.assertFalse(doc["authorized_dispatch"])

    def test_never_accepts_headers_neighbors_or_trailing_comment(self):
        source = b"def f():\n    # before suite\n    return 14  # after suite\n\ndef g(): return 3\n"
        for old, new in (("f()", "h()"), ("before suite", "amended"), ("after suite", "amended"),
                         ("return 3", "return 6"), ("return 14", "return 14"),
                         ("return 14", "return 19\n\noutside = 1")):
            with self.subTest(old=old, new=new), self.assertRaises(Exception):
                review._inspect(source, proposal(old, new), "s.py", "f")

    def test_duplicate_keys_and_duplicate_text_are_refused(self):
        for reply in (b'{"before":"14","before":"15","after":"16"}', proposal("14", "15"),
                      b'{"before":"14","after":"\\ud800"}',
                      b'{"before":"14","after":"16","extra":false}'):
            with self.subTest(reply=reply), self.assertRaises(Exception):
                review._inspect(b"def f(): return 14 + 14\n", reply, "s.py", "f")

    def test_ast_normalization_is_not_a_declaration_spelling_match(self):
        with self.assertRaises(Exception):
            review._inspect("def K(): return 41".encode(), proposal("41", "42"), "s.py", "K")

    @unittest.skipUnless(__import__('os').name == 'nt', 'Windows fixed-volume staging; Linux tested by installed witness')
    def test_two_files_and_external_pins(self):
        with tempfile.TemporaryDirectory() as tmp:
            at = Path(tmp).resolve()
            root = at / "installed"
            root.mkdir()
            src = at / "input.py"
            patchfile = at / "candidate.json"
            before = b"def demo(): return 7\n"
            change = proposal("7", "8")
            src.write_bytes(before)
            patchfile.write_bytes(change)
            args = ["--source", str(src), "--source-sha256", digest(before),
                    "--proposal", str(patchfile), "--proposal-sha256", digest(change),
                    "--target", "calc.py", "--symbol", "demo"]
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(review.main(args, installed_root=root), 0)
            self.assertEqual(json.loads(out.getvalue())["status"], "STATIC_SCOPE_MATCH")
            self.assertFalse(err.getvalue())
            self.assertEqual(src.read_bytes(), before)
            self.assertEqual(patchfile.read_bytes(), change)
            args[7] = "0" * 64
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(review.main(args, installed_root=root), 2)
            self.assertFalse(out.getvalue())
            self.assertEqual(json.loads(err.getvalue())["status"], "HOLD")

    def test_argument_shape_and_visible_control(self):
        # Args never interpret candidate data as another input path.
        with self.assertRaises(Exception):
            review._options(["--source", "/n"] * 7)
        raw = b"def f(): return 42 # \x1b tail\n"
        doc = review._inspect(raw, proposal("42", "43"), "s.py", "f")
        self.assertNotIn("\x1b", doc["diff"])
