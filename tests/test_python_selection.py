"""Original R31/R32 public entry path. These synthetic catalogs are not benchmarks."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest

from distillflow import FilePersonal, LocalContext, LocalEntry, LocalVersion, manifest_sha256
from distillflow.python_selection import select_python_context


@contextmanager
def catalog(sources):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        files = FilePersonal.initialize(root / "catalog.p30db",
                                       principal_id="operator", project_id="python")
        pin = files.installation
        entries = []
        for i, (label, text) in enumerate(sources.items()):
            data = text.encode()
            path = root / f"input{i}.dat"
            path.write_bytes(data)
            delivery = files.deliver(files.approve_new(
                path, sha256=sha256(data).hexdigest(), length=len(data)))
            entries.append(LocalEntry(label, LocalVersion.from_delivery(delivery)))
        entries = tuple(entries)
        with LocalContext.open(files, retained_installation=pin, entries=entries,
                               expected_manifest_sha256=manifest_sha256(pin, entries)) as view:
            yield view


@unittest.skipUnless(os.name == "nt", "uses the native Windows FILE custody fixture")
class PythonSelection(unittest.TestCase):
    def test_forward_closure_and_required(self):
        src = {"noise.py": "def debug(): return 42",
               "fees.py": "from rates import VAT as tax\ndef price(n): return n*tax",
               "rates.py": "VAT=0.2",
               "policy.py": "MAX=200",
               "app.py": "import fees as f\ndef total(n): return f.price(n)+n"}
        with catalog(src) as view:
            roots = (("app.py", "total"),)
            args = dict(allowed=tuple(src), roots=roots)
            result = select_python_context(view, **args)
            self.assertIsNone(result["fallback_reason"])
            self.assertEqual(tuple(t[0] for t in result["optimized"]),
                             ("fees.py", "rates.py", "app.py"))
            for extra in (dict(required=("policy.py",)), dict(task="Respect policy.py.")):
                plan = select_python_context(view, **args, **extra)
                self.assertEqual(plan["optimized"], plan["original"][1:])
            with self.assertRaises(ValueError):
                select_python_context(view, **args, required=("unapproved.py",))
            with self.assertRaises(ValueError):
                select_python_context(view, allowed=tuple(src), roots=(("other.py","debug"),))
            narrow = select_python_context(view, allowed=("app.py", "fees.py"), roots=roots)
            self.assertEqual(narrow["fallback_reason"], "UNRESOLVED_IMPORT")
            self.assertEqual(narrow["optimized"], narrow["original"])
            self.assertEqual(len(narrow["optimized"]), 2)
        with self.assertRaises(ValueError):
            select_python_context(view, **args)

    def test_uncertainty_returns_review_set_without_running_source(self):
        for src in ("@register\ndef f(): return 1",
                    "from x import missing\ndef f(): return missing()",
                    "def f(): return getattr(x,'n')",
                    "def f(): return unbound",
                    "def f():\n    import hidden",
                    "def f(): return 1\ndef f(): return 2",
                    "from x import *\ndef f(): return 1",
                    "def f(:",
                    "raise RuntimeError()\ndef f(): return 1"):
            with self.subTest(src=src):
                with catalog({"app.py":src, "x.py":"N=100"}) as view:
                    plan = select_python_context(view, allowed=("app.py","x.py"),
                                                 roots=(("app.py","f"),))
                    self.assertTrue(plan["fallback_reason"])
                    self.assertEqual(plan["optimized"], plan["original"])

    def test_concatenated_cjk_and_unapproved_full_path_are_not_pruned(self):
        src = {"app.py":"def f(x): return x*2","noise.py":"Y=13","policy.py":"MAX=200"}
        args=dict(allowed=tuple(src),roots=(("app.py","f"),))
        with catalog(src) as view:
            for text in ("\u8bf7\u53c2\u8003policy.py\u4e2d\u7684\u8bbe\u8ba1",
                         "Read policy.py.", "policy.py\u4e2d\u7684\u53d8\u91cf"):
                result=select_python_context(view,task=text,**args)
                self.assertEqual(tuple(t[0] for t in result["optimized"]),("app.py","policy.py"))
            for text in ("read src/policy.py",r"read src\policy.py",r"read C:\src\policy.py",
                         "read /src/policy.py", "read policy.PY"):
                result=select_python_context(view,task=text,**args)
                self.assertEqual(result["fallback_reason"],"TASK_OUTSIDE_CATALOG")
                self.assertEqual(result["optimized"],result["original"])

    def test_mutual_imports_terminate_and_preserve_order(self):
        src = {"q.py":"import p\ndef present(): return p.hello()",
               "noise.py":"x=1", "p.py":"import q\ndef hello(): return 7"}
        with catalog(src) as view:
            plan = select_python_context(view, allowed=tuple(src), roots=(("p.py","hello"),))
            self.assertIsNone(plan["fallback_reason"])
            self.assertEqual([t[0] for t in plan["optimized"]], ["q.py","p.py"])


if __name__ == "__main__":
    unittest.main()
