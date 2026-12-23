import io
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from distillflow import task_intent_review as subject
from distillflow.selected_task_intent import _prepare_raw
from distillflow.state import canonical, digest


class FullRoleDiffTests(TestCase):
    def args(self, before, after, left=None, right=None):
        left = left or str(Path.cwd() / "baseline.txt")
        right = right or str(Path.cwd() / "revised.txt")
        return ["--comparison-profile", "full-role-diff-v1",
                "--baseline-source", left, "--baseline-source-sha256", digest(before),
                "--revised-source", right, "--revised-source-sha256", digest(after)]

    def run_review(self, before, after, args=None, prepare_patch=None):
        if args is None:
            args = self.args(before, after)
        files = {str(Path.cwd() / "baseline.txt"): before, str(Path.cwd() / "revised.txt"): after}
        def read(path, pin, root, limit):
            body = files[path]
            if digest(body) != pin or len(body) > limit:
                raise ValueError("bad pin or limit")
            return body
        buf = io.BytesIO()
        with patch.object(subject, "_read_pinned", side_effect=read) as reader, \
                patch.object(subject.sys, "stdout", buffer=buf):
            if prepare_patch is None:
                code = subject.main(args, installed_root="installed")
            else:
                with patch.object(subject, "_prepare_raw", side_effect=prepare_patch):
                    code = subject.main(args, installed_root="installed")
        return code, json.loads(buf.getvalue()), reader.call_count, buf.getvalue()

    def clean(self, result):
        self.assertFalse(any(result[k] for k in ("dispatch", "release", "execution_eligible", "formal_acceptance", "adoption", "retention")))
        self.assertTrue(result["advisory_only"])
        self.assertNotIn("instruction_request", result)

    def no_body(self, result, wire, marker):
        self.assertNotIn("groups", result)
        self.assertNotIn("baseline_sequence", result)
        self.assertNotIn("revised_sequence", result)
        self.assertNotIn(marker, wire)
        self.clean(result)

    def test_plain_suggested_and_inferred_edits_legacy_projection_unchanged(self):
        before = b"Goal: G\nInference: old\nSuggestion: alpha\n"
        after = b"Goal: G\nInference: new\nSuggestion: beta\n"
        old = subject._compare(before, _prepare_raw(before,digest(before)), after,
                               _prepare_raw(after,digest(after)), {})
        self.assertFalse(old["projected_content_changed"])
        code, r, reads, _ = self.run_review(before, after)
        self.assertEqual((code,reads,r["status"]),(0,2,"FULL_ROLE_DIFF_REVIEW"))
        self.clean(r)
        self.assertTrue(r["role_counts_changed"] and r["ordered_sequence_changed"])
        self.assertFalse(r["raw_only_changed"] or r["crlf_only_changed"])
        found={(g["role"],g["text"]):(g["baseline_count"],g["revised_count"]) for g in r["groups"]}
        self.assertEqual(found["inferred","old"],(1,0))
        self.assertEqual(found["inferred","new"],(0,1))
        self.assertEqual(found["suggested","alpha"],(1,0))
        self.assertEqual(found["suggested","beta"],(0,1))

    def test_duplicate_ranges_and_interleaved_reorder(self):
        before=b"Goal: G\nRequirement: X\nSuggestion: Y\nRequirement: X\n"
        after=b"Goal: G\nRequirement: X\nRequirement: X\nSuggestion: Y\n"
        _,r,_,_=self.run_review(before,after)
        self.assertFalse(r["role_counts_changed"])
        self.assertTrue(r["ordered_sequence_changed"] and r["order_only_changed"])
        g=next(x for x in r["groups"] if x["role"]=="confirmed")
        self.assertEqual((g["baseline_count"],g["revised_count"]),(2,2))
        self.assertEqual([before[s:e] for s,e in g["baseline_ranges"]],[b"X",b"X"])
        ix=lambda seq:[(r["groups"][i]["role"],r["groups"][i]["text"]) for i in seq]
        self.assertEqual(ix(r["baseline_sequence"]),[("goal","G"),("confirmed","X"),("suggested","Y"),("confirmed","X")])
        self.assertNotEqual(r["baseline_sequence"],r["revised_sequence"])
        _,r2,_,_=self.run_review(before,b"Goal: G\nRequirement: X\nSuggestion: Y\n")
        self.assertTrue(r2["role_counts_changed"] and r2["ordered_sequence_changed"])
        self.assertFalse(r2["order_only_changed"])

    def test_role_switch_and_spaces_are_exact(self):
        before=b"Goal: G\nInference:  text  \n"
        after=b"Goal: G\nSuggestion:  text  \n"
        _,r,_,_=self.run_review(before,after)
        values={(g["role"],g["text"]):(g["baseline_count"],g["revised_count"]) for g in r["groups"]}
        self.assertEqual(values["inferred"," text  "],(1,0))
        self.assertEqual(values["suggested"," text  "],(0,1))

    def test_unicode_byte_ranges_and_crlf_only(self):
        before="Goal: 目标\r\nSuggestion: 保留空格 \r\n".encode()
        after=before.replace(b"\r\n",b"\n")
        _,r,_,_=self.run_review(before,after)
        self.assertTrue(r["raw_only_changed"] and r["crlf_only_changed"])
        self.assertFalse(r["role_counts_changed"] or r["ordered_sequence_changed"])
        for g in r["groups"]:
            for source,field in ((before,"baseline_ranges"),(after,"revised_ranges")):
                for s,e in g[field]: self.assertEqual(source[s:e],g["text"].encode())
        for raw in (after.replace(b"\n",b"\r"),after.rstrip(b"\n")):
            _,x,_,_=self.run_review(after,raw)
            self.assertTrue(x["raw_only_changed"])
            self.assertFalse(x["crlf_only_changed"])
        _,same,_,_=self.run_review(after,after)
        self.assertFalse(same["source_bytes_changed"] or same["raw_only_changed"] or same["crlf_only_changed"])

    def test_wrong_pin_never_emits_other_side(self):
        before=b"Goal: SECRET_MARKER\n";after=b"Goal: G\n"
        args=self.args(before,after);args[-1]="0"*64
        code,r,reads,wire=self.run_review(before,after,args)
        self.assertEqual((code,r["status"],reads),(2,"HOLD",2))
        self.no_body(r,wire,b"SECRET_MARKER")

    def test_opaque_mixed_and_ambiguity_in_either_side(self):
        valid=b"Goal: SECRET_MARKER\n"
        for bad,status in ((b"unlabeled", "UNSUPPORTED_COMPARISON"),
                           (b"plain\nConflict: SECRET_MARKER\n", "HOLD"),
                           (b"Goal: G\nAmbiguity: SECRET_MARKER\n", "CLARIFY"),
                           (b"Goal: G\nRequirement: Do X\nRequirement: Do not X\n", "CLARIFY")):
            for before,after,side in ((bad,valid,"baseline"),(valid,bad,"revised")):
                code,r,reads,wire=self.run_review(before,after)
                self.assertEqual((code,r["status"],reads),(2,status,2))
                self.no_body(r,wire,b"SECRET_MARKER")
                if status=="CLARIFY": self.assertEqual([x["side"] for x in r["clarification"]],[side])
        _,r,_,wire=self.run_review(b"Goal: G\nConflict: SECRET_MARKER\n",b"Goal: H\nAmbiguity: SECRET_MARKER\n")
        self.assertEqual([x["side"] for x in r["clarification"]],["baseline","revised"])
        self.no_body(r,wire,b"SECRET_MARKER")
        for pair in ((b"opaque",b"Goal: G\nConflict: SECRET_MARKER\n"),(b"Goal: G\nConflict: SECRET_MARKER\n",b"opaque")):
            _,r,_,wire=self.run_review(*pair)
            self.assertEqual(r["status"],"UNSUPPORTED_COMPARISON")
            self.assertNotIn("clarification",r)
            self.no_body(r,wire,b"SECRET_MARKER")

    def test_malformed_arguments_before_reads(self):
        before=after=b"Goal: G\n"; a=self.args(before,after)
        malformed=[a[:-1],a+["--baseline-packet","extra"],a[:-2]+a[2:4],
                   a[:1]+["wrong"]+a[2:],a[:3]+["relative.txt"]+a[4:],
                   a[:5]+["A"*64]+a[6:],a+["--use-reviewed-sha256","0"*64]]
        for args in malformed:
            with self.subTest(args=args):
                code,r,reads,_=self.run_review(before,after,args)
                self.assertEqual((code,r["status"],reads),(2,"HOLD",0))
        rev=[v for pair in reversed(list(zip(a[::2],a[1::2]))) for v in pair]
        self.assertEqual(self.run_review(before,after,rev)[0],0)

    def test_corrupt_local_record_range_fails_closed(self):
        import base64
        before=b"Goal: G\nRequirement: X\n";after=b"Goal: H\nRequirement: Y\n"
        def prepare(raw,pin):
            packet=_prepare_raw(raw,pin)
            req=packet["instruction_request"]
            doc=json.loads(base64.b64decode(req["original_b64"]))
            doc["records"][1]["ranges"]=[[0,1]]
            raw_doc=canonical(doc)
            req["original_b64"]=base64.b64encode(raw_doc).decode()
            req["sha256"]=digest(raw_doc)
            return packet
        code,r,_,_=self.run_review(before,after,prepare_patch=prepare)
        self.assertEqual((code,r["status"]),(2,"HOLD"))
        self.assertNotIn("groups",r)

    def test_output_bound(self):
        a=b"Goal: G\n"
        with patch.object(subject,"_MAX_PACKET",128):
            code,r,_,_=self.run_review(a,a)
        self.assertEqual((code,r["status"]),(2,"HOLD"))

    def test_legacy_main_exact_wire_unchanged(self):
        before=b"Goal: G\nRequirement: X\n";after=b"Goal: G\nRequirement: Y\n"
        bp=_prepare_raw(before,digest(before));ap=_prepare_raw(after,digest(after))
        inputs=dict(baseline_packet_sha256=digest(canonical(bp)+b"\n"),baseline_source_sha256=digest(before),revised_source_sha256=digest(after))
        expected=canonical(subject._compare(before,bp,after,ap,inputs))+b"\n"
        files={str(Path.cwd()/k):v for k,v in (("legacy-packet.json",canonical(bp)+b"\n"),("baseline.txt",before),("revised.txt",after))}
        args=[]
        for role,(path,body) in zip(("baseline-packet","baseline-source","revised-source"),files.items()):
            args += ["--"+role,path,"--"+role+"-sha256",digest(body)]
        def read(path,pin,root,limit): return files[path]
        buf=io.BytesIO()
        with patch.object(subject,"_read_pinned",side_effect=read),patch.object(subject.sys,"stdout",buffer=buf):
            self.assertEqual(subject.main(args,installed_root="installed"),0)
        self.assertEqual(buf.getvalue(),expected)
        self.assertNotIn(b"FULL_ROLE_DIFF",expected)

    def test_actual_source_main_cli_files(self):
        before=b"Goal: G\nInference: old\n";after=b"Goal: G\nInference: new\n"
        checkout=Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as directory:
            root=Path(directory).resolve();left=root/"baseline.txt";right=root/"revised.txt"
            left.write_bytes(before);right.write_bytes(after)
            code="import sys;from pathlib import Path;from distillflow.task_intent_review import main;raise SystemExit(main(sys.argv[1:],installed_root=Path.cwd()))"
            run=subprocess.run([sys.executable,"-B","-c",code,*self.args(before,after,str(left),str(right))],cwd=checkout,capture_output=True,timeout=20)
            self.assertEqual(run.returncode,0,run.stderr)
            r=json.loads(run.stdout);self.assertEqual(r["status"],"FULL_ROLE_DIFF_REVIEW")
            self.assertTrue(r["role_counts_changed"])
            self.assertEqual(left.read_bytes(),before);self.assertEqual(right.read_bytes(),after)
            wrong=self.args(before,after,str(left),str(right));wrong[-1]="0"*64
            denied=subprocess.run([sys.executable,"-B","-c",code,*wrong],cwd=checkout,capture_output=True,timeout=20)
            self.assertEqual(denied.returncode,2)
            self.assertNotIn("groups",json.loads(denied.stdout))
            self.assertEqual(left.read_bytes(),before);self.assertEqual(right.read_bytes(),after)

    def test_invalid_encoding_size_and_controls(self):
        valid=b"Goal: SECRET_MARKER\n"
        bads=(b"\xef\xbb\xbfGoal: G\n",b"Goal: \xff\n",b"Goal: G\x00\n",b"Goal: "+b"x"*8192,b"")
        for bad in bads:
            for before,after in ((valid,bad),(bad,valid)):
                code,result,_,wire=self.run_review(before,after)
                self.assertEqual((code,result["status"]),(2,"HOLD"))
                self.no_body(result,wire,b"SECRET_MARKER")
