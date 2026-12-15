import ast
import json
import unittest

from benchmarks.r35_holdout import CASES, case_data, grade


class HoldoutTests(unittest.TestCase):
    def test_task_scope(self):
        self.assertEqual(len(CASES), 4)
        for i, case in enumerate(CASES):
            info=case_data(case)
            self.assertEqual(len(info["files"]), 8)
            self.assertEqual(info["order"][0], ("original","optimized")[i%2])
            for name, body in info["files"].items():
                self.assertTrue(0 < len(body) <= 8192)
                tree=ast.parse(body)
                if name==info["root"]:
                    self.assertIn(info["symbol"], {node.name for node in tree.body
                                                   if isinstance(node, ast.FunctionDef)})

    def test_trace_types(self):
        answer = {"files":["queueing.py","quota.py","attempts.py"],
                  "results":[["OPEN",3],["FULL",3],["HOLD",1],["HOLD",0],["HOLD",2]]}
        self.assertTrue(grade("dispatch",json.dumps(answer)))
        answer["results"][2][1]=True
        self.assertFalse(grade("dispatch",json.dumps(answer)))

    def test_repair(self):
        answer={"file":"spans.py","function":"contains","op":"<",
                "results":[None,"A","A","B","B",None]}
        self.assertTrue(grade("ranges",json.dumps(answer)))
        answer["op"]="<="
        self.assertFalse(grade("ranges",json.dumps(answer)))

    def test_mutations(self):
        for rows in ([[1,-1,1,False],[2,3,1,True],[1,5,2,False]],
                     [[1,1,0,True],[0,-1,0,False],[2,4,1,False]]):
            self.assertTrue(grade("mutants",json.dumps({"tests":rows})))
        for rows in ([[0,0,1,True],[1,1,0,True],[0,2,1,False]],
                     [[1,-1,1,False],[1,1,0,True],[1,1,0,True]],
                     [[1,-1,1,0],[2,3,1,True],[1,5,2,False]]):
            self.assertFalse(grade("mutants",json.dumps({"tests":rows})))

    def test_history(self):
        answer={"expression":"label.strip()","result":["Build","Dev","CI"]}
        self.assertTrue(grade("history",json.dumps(answer)))
        answer["result"].append("private:tmp")
        self.assertFalse(grade("history",json.dumps(answer)))
        self.assertFalse(grade("history",'{"expression":"key","expression":"label.strip()",'
                                         '"result":["Build","Dev","CI"]}'))
