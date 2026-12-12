import unittest
from inventory import inventory

PIN="a"*40
M=(("1"*64)+"  a.txt\n"+("2"*64)+"  sub/b.txt\n").encode()
T={"sha":PIN,"truncated":False,"tree":[{"path":"base/a.txt","mode":"100644","type":"blob"}]}

class Audit(unittest.TestCase):
    def test_present_and_absent(self):
        d=inventory(M,T,PIN,"base")
        self.assertEqual(d["listed_regular"],1)
        self.assertEqual(d["results"][1]["status"],"NOT_LISTED_AT_PIN")
        self.assertFalse(d["ready_to_close"])
    def test_symlink_is_not_file(self):
        x={**T,"tree":[{**T["tree"][0],"mode":"120000"}]}
        self.assertEqual(inventory(M,x,PIN,"base")["results"][0]["status"],"WRONG_OBJECT_TYPE")
    def test_incomplete_or_wrong_pin(self):
        for x in ({**T,"truncated":True},{**T,"sha":"b"*40}):
            with self.assertRaises(ValueError): inventory(M,x,PIN,"base")
    def test_bad_paths_or_duplicate(self):
        for m in (M+M,M.replace(b"sub/b",b"../b"),M.replace(b"sub/b",b"/b"),b""):
            with self.assertRaises(ValueError): inventory(m,T,PIN,"base")
    def test_ambiguous_tree(self):
        with self.assertRaises(ValueError):
            inventory(M,{**T,"tree":T["tree"]*2},PIN,"base")

if __name__=="__main__":
    unittest.main()
