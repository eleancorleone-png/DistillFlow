"""Narrow 016 contracts; native installed trial is tested separately."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from distillflow import personal_fixture_cli as cli
from distillflow._ollama import digest, wire


class PublicHalfDependencyProfile(unittest.TestCase):
    def setUp(self):
        self.half = cli.txn._half_fixture()
        self.old = digest(wire(self.half))
        self.new = "8c380f59e141443652bd7a040eece19332337bb23b449e8c6e3b72639bda0483"
        self.dep = "acd850809cc337e7c3654ea59f4fca85d2e4fc149faf903b28ff883c7385c309"
        self.args = SimpleNamespace(fixture_sha256=self.new, preview="fixture", preview_sha256=digest(b"{}"))
        self.spec = dict(target="logic.py", symbol="half", task="Round odd values up.",
                         required=["half_context.py"], files={
                             "logic.py": dict(expected_bytes=31, expected_sha256=digest(self.half["source_utf8"].encode())),
                             "half_context.py": dict(expected_bytes=36, expected_sha256=self.dep)})
        self.installation = SimpleNamespace(principal_id="operator", project_id="public-half-fixture")

    def test_descriptor_pins_exact_bytes_and_old_descriptor_is_unchanged(self):
        self.assertEqual(self.old, "b4b29bd2e2f03f1866076268291b11473dd5a6340b3991774dbdf928ec95a986")
        descriptor = cli._dependency_fixture(self.old)
        self.assertEqual(digest(wire(descriptor)), self.new)
        dep = descriptor["required"][0]
        self.assertEqual((len(dep["utf8"].encode()), digest(dep["utf8"].encode())), (36, self.dep))

    def test_known_pins_enforce_exact_pre_file_scope(self):
        def probe(spec, pin, expected):
            self.args.fixture_sha256 = pin
            def catalog(args, *, accept):
                self.assertIs(accept(spec, self.installation), expected)
                raise RuntimeError("before FILE")
            with patch.object(cli, "_json", return_value=(b"{}", {})), patch.object(cli, "_catalog", side_effect=catalog) as called:
                with self.assertRaisesRegex(RuntimeError, "before FILE"):
                    cli._inputs(self.args, self.half)
                called.assert_called_once()
        probe(self.spec, self.new, True)
        probe(self.spec, self.old, False)
        probe(dict(self.spec, required=[]), self.new, False)
        probe(dict(self.spec, required=["logic.py"]), self.new, False)
        probe(dict(self.spec, required=["half_context.py", "half_context.py"]), self.new, False)
        probe(dict(self.spec, files={**self.spec["files"], "third.py": {}}), self.new, False)
        probe(dict(self.spec, files={**self.spec["files"], "half_context.py": {
            "expected_bytes": 36, "expected_sha256": "0" * 64}}), self.new, False)
        probe(dict(self.spec, required=[], files={"logic.py": self.spec["files"]["logic.py"]}), self.old, True)

    def test_exact_snapshot_cannot_be_satisfied_by_matching_prefix(self):
        payload = b"# Public half fixture context only.\n"
        view = Mock()
        view.read.return_value = {"data": payload, "snapshot": {"snapshot_bytes": 37, "sha256": self.dep}}
        with self.assertRaisesRegex(ValueError, "FIXTURE_SNAPSHOT"):
            cli._exact_snapshot(view, "half_context.py", payload, 36, self.dep)
        view.read.return_value["snapshot"]["snapshot_bytes"] = 36
        cli._exact_snapshot(view, "half_context.py", payload, 36, self.dep)
