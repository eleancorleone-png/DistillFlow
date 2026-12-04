import unittest
from distillflow.contracts import SyntheticRequest, Command
from distillflow.synthetic import EchoFixture

class AlternateFixture:
    def echo(self, request):
        from distillflow.contracts import SyntheticResult
        return SyntheticResult(request.fixture_id, request.text)

class Tests(unittest.TestCase):
    def test_echo(self):
        self.assertEqual(EchoFixture().echo(SyntheticRequest("1", "f1", "原文")).text, "原文")
    def test_replacement(self):
        r = SyntheticRequest("1", "f1", "text")
        self.assertEqual(EchoFixture().echo(r), AlternateFixture().echo(r))
    def test_invalid(self):
        for r in (SyntheticRequest("2", "f", "x"), SyntheticRequest("1", "", "x"), SyntheticRequest("1", "f", 1), {}):
            with self.subTest(r=r), self.assertRaises(ValueError):
                EchoFixture().echo(r)
    def test_explicit_synthetic(self):
        self.assertEqual(EchoFixture().echo(SyntheticRequest("1", "f", "x")).evidence_kind, "synthetic_only")
    def test_command_shape_only(self):
        c = Command("1", "c", "p", "project", "rev", "example", {})
        self.assertEqual(c.project_id, "project")
        self.assertFalse(hasattr(c, "execute"))
