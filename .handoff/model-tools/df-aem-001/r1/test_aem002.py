from pathlib import Path
import hashlib
import json
import tempfile
import unittest
import aem002 as a
import strategy as s

H="a"*40
B="b"*40
T="Q04-SAMPLE"
REC=f".handoff/checkpoints/{T}/integration-receipt.json"
PROMPT=f".handoff/checkpoints/{T}/execution-prompt.md"
PRIVATE=b"not_for_public_abc"
SENTINEL="PRIOR_ADVICE_SENTINEL"


def encode(d):
    return json.dumps(d).encode()


class TestAem002(unittest.TestCase):
    def setUp(self):
        task={"task_id":T,"receipt":REC.removeprefix(".handoff/"),
              "status":"BOUNDED","whole_W07_closed":False,"formal_W07_acceptance_delta":0,
              "execution_prompt":{"path":PROMPT.removeprefix(".handoff/"),"commit":H}}
        gs={"baseline":{"prd":{"sha256":hashlib.sha256(PRIVATE).hexdigest()}}}
        self.src={
            s.RAW+H+"/.handoff/STATE.json":encode({"current_task":task,"global_state":gs, "recommendation":SENTINEL}),
            s.RAW+H+"/.handoff/NEXT_TASK.json":encode({"current_w07_personal":task, "recommendation":SENTINEL}),
            s.RAW+H+"/.handoff/AGENTS.md":b"locators only",
            s.RAW+H+"/"+REC:encode({"task":T,"status":"BOUNDED","verification":{"passed":1,"synthetic":True}}),
            s.RAW+H+"/"+PROMPT:(f"# {T}\n"+SENTINEL).encode(),
        }
        self.heads=[H,H]
        self.calls=[]

    def read(self,url):
        self.calls.append(url)
        if url==s.API+"git/ref/heads/"+s.BRANCH:
            return encode({"object":{"sha":self.heads.pop(0)}})
        if url in self.src:
            return self.src[url]
        raise FileNotFoundError(url)

    def collect(self, **kw):
        return a.make_packet(base=H,read=self.read,include_governance=False,**kw)

    def test_coherent_input_positive_and_de_dupe(self):
        packet=self.collect(at=H)
        self.assertEqual(packet["current"]["task_id"],T)
        self.assertEqual(packet["receipts"][0]["facts"]["verification"]["passed"],1)
        self.assertEqual(packet["delta_status"],"equal")
        self.assertGreater(packet["measurements"]["cached_reads"],0)
        self.assertEqual(len(self.calls),len(set(self.calls)))
        self.assertFalse(packet["execution_authorized"])

    def test_advice_hidden_even_when_raw_state_was_read(self):
        result=self.collect(at=H)
        self.assertNotIn(SENTINEL,json.dumps(result))
        self.assertNotIn(SENTINEL,a.markdown(result))
        with self.assertRaises(ValueError):
            self.collect(at=H,expand=[H+":"+PROMPT])
        revealed=self.collect(at=H,mode="compare")
        self.assertIn(SENTINEL,a.markdown(revealed))

    def test_private_never_embedded_even_on_valid_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"private-prd"
            p.write_bytes(PRIVATE)
            result=self.collect(at=H,private_paths={"prd":p})
            wire=json.dumps(result)
            self.assertNotIn(str(p),wire)
            self.assertNotIn(PRIVATE.decode(),wire)
            self.assertEqual(result["private_sources"]["prd"]["status"],"verified_locally_not_embedded")
            p.write_bytes(b"other")
            self.assertEqual(self.collect(at=H,private_paths={"prd":p})["private_sources"]["prd"]["status"],"sha256_mismatch")

    def test_mismatch_cannot_supply_facts(self):
        self.src[s.RAW+H+"/"+REC]=encode({"task":"OTHER","status":"COMPLETED"})
        result=self.collect(at=H)
        self.assertFalse(result["receipts"][0]["facts"])
        self.assertTrue(result["conflicts"])

    def test_live_head_movement_is_never_cached(self):
        self.heads=[H,B]
        result=self.collect()
        self.assertEqual(result["freshness"],"head_moved")
        self.assertFalse(result["live_rechecked"])
        self.assertEqual(result["head"],H)
        self.assertEqual(result["later_head"],B)

    def test_malformed_nested_core_shape_is_reported_not_raised(self):
        self.src[s.RAW+H+"/.handoff/STATE.json"]=encode({"global_state":{"baseline":None,"w07":[]}})
        packet=self.collect(at=H)
        self.assertIn("invalid_structure:global_state.baseline",packet["conflicts"])
        self.assertIn("invalid_structure:global_state.w07",packet["conflicts"])

    def test_git_commit_root_tree_matches_rest_schema(self):
        from unittest.mock import patch
        outputs=(b"commit\n",(B+"\n").encode())
        with patch.object(a,"git_output",side_effect=outputs):
            with tempfile.TemporaryDirectory() as d:
                result=json.loads(a.git_transport(d)(s.API+"git/commits/"+H))
                self.assertEqual(result,{"sha":H,"tree":{"sha":B}})

    def test_scope_and_historical_limit_remain_explicit(self):
        result=self.collect(at=H,expand=[H+":"+REC])
        self.assertIn(H+":"+REC,result["originals"])
        self.assertFalse(result["coverage"]["full_history_claimed"])
        with self.assertRaises(ValueError):
            self.collect(at=H,expand=[B+":"+REC])


if __name__=="__main__":
    unittest.main()
