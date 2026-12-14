"""Run from the directory containing private manifest relative paths."""
from split_inventory import ATTEMPT, P, externals, graph, inputs, inspect, read
from pathlib import Path
import sys
import unittest


class TestSplit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = inputs(sys.argv[1])
        cls.src = Path(sys.argv[2])
        cls.r = inspect(cls.paths, cls.src)["roles"]
        cls.obj = {n: externals(read(p, P["pins"][n])) for n,p in cls.paths.items()}

    def test_split(self):
        c = self.r["controller"]
        self.assertEqual(c["entries"], {"wmain":"controller_transport_entry_r1.obj"})
        self.assertEqual(c["not_reached_from_entry"], ["nc05_at_use_r1.obj","nc05_control_hash_abi.obj","nc05_guard_r1.obj"])
        self.assertEqual(len(c["project_undef"]), 7)
        self.assertEqual(len(c["project_undef_from_entry"]), 2)
        self.assertEqual(c["attempt_users"], [])

    def test_executor(self):
        e = self.r["executor"]
        self.assertEqual(e["entries"], {"wmain":"executor_entry_r2.obj"})
        self.assertEqual(e["attempt_users"], ["executor_entry_r2.obj"])
        self.assertEqual(e["not_reached_from_entry"], [])
        self.assertEqual(len(e["project_undef_from_entry"]), 5)

    def test_observer(self):
        self.assertEqual(self.r["observer"]["entries"], {})

    def test_duplicate_entry(self):
        with self.assertRaisesRegex(ValueError, "MULTIDEF:wmain"):
            graph(self.obj, ["controller_transport_entry_r1.obj","executor_entry_r2.obj"])

    def test_duplicate_project(self):
        with self.assertRaisesRegex(ValueError, "MULTIDEF:"+ATTEMPT):
            graph(self.obj, ["nc05_at_use_r1.obj","nc05_ipc_client_byte_r2.obj"])

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "INPUT_SET"):
            inspect({}, self.src)

    def test_source_sequence(self):
        b = read(self.src/"executor_entry_r2.c",P["entries"]["executor"]["source_sha256"])
        seq = [b"if (argc != 1)",b"if (!capture_identity(&first))", b"const int sodium_status = sodium_init();",
               b"if (sodium_status != 0 && sodium_status != 1) return HOLD_CRYPTO_INITIALIZATION;",
               b"if (!df_nc05_native_read_registration_r1", b"if (!capture_identity(&last)",ATTEMPT.encode()+b"("]
        self.assertTrue(all(b.count(t)==1 for t in seq))
        self.assertEqual([b.index(t) for t in seq],sorted(b.index(t) for t in seq))


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
