"""Focused private launch regression fixtures. No installed product."""
import ast, contextlib, json, os, re, runpy, sys, unittest
from pathlib import Path
from types import SimpleNamespace
root=Path(__file__).resolve().parents[1]
def need(ok):
    if not ok: raise ValueError
def decoder(path):
    fn,=[n for n in ast.parse(path.read_bytes()).body if isinstance(n,ast.FunctionDef)
         and n.name=="_decode_private"]
    ns=dict(_need=need,json=json,re=re)
    exec(compile(ast.Module([fn],[]),"<fixture>","exec"),ns)
    return ns["_decode_private"]

class Focus(unittest.TestCase):
    def test_nul_and_replay(self):
        decode=decoder(root/"distillflow/local_verify_result.py")
        fields=["register-v1","a"*32,"directory","id","destination","REVISION"]
        encode=lambda a:json.dumps(a,separators=(",",":")).encode()
        raw=encode(fields)
        self.assertEqual(decode(raw,fields[0])[1],fields[2:])
        for i in range(len(fields)):
            bad=fields.copy()
            bad[i]+=chr(0)
            self.assertIn(chr(0),json.loads(encode(bad))[i])
            self.assertRaises(ValueError,decode,encode(bad),fields[0])
        for wire in (raw+raw,raw+b" ",b"x"*2049):
            self.assertRaises(ValueError,decode,wire,fields[0])
        entry=runpy.run_path(str(root/"tools/private_entry_v3.py"))
        receipt=dict(status="REGISTERED_V1",current="REVISION",nonce="a"*32,descriptor_sha256="b"*64)
        self.assertRaises(entry["Refused"],entry["_receipt_pin"],receipt,"c"*32,"REVISION")
        self.assertRaises(entry["Refused"],entry["_receipt_pin"],receipt,"a"*32,"ORIGINAL")

    def test_v2_frame_accepts_exact_binding_only(self):
        decode=decoder(root/"distillflow/local_verify_result.py")
        fields=["register-v2","a"*32,"directory","id","destination","REVISION","b"*64]
        encode=lambda a:json.dumps(a,separators=(",",":")).encode()
        self.assertEqual(decode(encode(fields),"register-v2")[1],fields[2:])
        for bad in (fields[:-1], fields[:-1]+["A"*64], fields+["extra"]):
            self.assertRaises(ValueError,decode,encode(bad),"register-v2")
        self.assertRaises(ValueError,decode,encode(fields),"register-v1")

    def test_desktop_expected_binding_cannot_fall_back_to_legacy_prompt(self):
        entry=runpy.run_path(str(root/"tools/private_entry_v3.py"))
        frame=entry["_confirm_frame"]
        req=SimpleNamespace(project_directory="dir",project_id="project",
                            selection="selection",current="ORIGINAL",expected_binding="b"*64)
        role,fields=entry["_registration_fields"](req)
        self.assertEqual((role,fields[-1]),("register-v2","b"*64))
        prompt=dict(status="CONFIRM_LOCAL_RESULT_REGISTRATION",
                    current="ORIGINAL",confirmation_id="a"*32)
        self.assertRaises(entry["Refused"],frame,prompt,"ORIGINAL","b"*64)
        self.assertRaises(entry["Refused"],frame,{**prompt,"binding_sha256":"c"*64},
                          "ORIGINAL","b"*64)
        self.assertEqual(json.loads(frame({**prompt,"binding_sha256":"b"*64},
                                         "ORIGINAL","b"*64))["binding_sha256"],"b"*64)
        self.assertEqual(json.loads(frame(prompt,"ORIGINAL",None)),prompt)

    def test_private_selection_request_has_no_editor_binding_or_text(self):
        decode=decoder(root/"distillflow/local_verify_result.py")
        fields=["select-v1","a"*32,"directory","id"]
        encode=lambda a:json.dumps(a,separators=(",",":")).encode()
        self.assertEqual(decode(encode(fields),"select-v1")[1],fields[2:])
        for extra in ("b"*64,"--original","arbitrary model text"):
            self.assertRaises(ValueError,decode,encode([*fields,extra]),"select-v1")

    def test_second_consumption_rejected(self):
        import threading
        tree=ast.parse((root/"distillflow/local_verify_result.py").read_bytes())
        fn,=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="_private_request"]
        ns=dict(_need=need,_request_once=threading.Lock(),os=os,sys=sys,re=re)
        exec(compile(ast.Module([fn],[]),"<fixture>","exec"),ns)
        # A malformed first attempt also consumes admission, before any handle access.
        self.assertRaises(ValueError,ns["_private_request"],[])
        self.assertTrue(ns["_request_once"].locked())
        self.assertRaises(ValueError,ns["_private_request"],["register-v1","1"])

    def test_owned_channels_and_phases(self):
        for phase,expect in (("pre",73),("decline",73),("lost",74),("serve",75)):
            f=runpy.run_path(str(root/"tools/private_entry_v3.py"))["private_session"]
            g=f.__globals__
            def inputs(a):
                if phase=="pre": raise ValueError
                return ()
            def register(a,*,budget,operator):
                source,sink=operator
                self.assertTrue(source.fileno()>2 and sink.fileno()>2)
                sink.write(b"fixture\n")
                self.assertEqual(source.readline(32),b"decline\n")
                if phase=="decline": raise g["Refused"]()
                if phase=="lost": raise g["Uncertain"]()
                return 0
            g.update(_inputs=inputs,_registration=register,_serve=lambda *a,**kw:1)
            request=SimpleNamespace(action="register-and-prepare")
            self.assertRaises(TypeError,f,request,sys.stdin,sys.stdout)
            self.assertEqual(f(request,lambda line:b"decline"),expect)
            self.assertEqual(f(request,lambda line:b"decline"),74)
if __name__=="__main__": unittest.main()
