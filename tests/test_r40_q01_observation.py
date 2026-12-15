import json
from hashlib import sha256
import socket
import subprocess
import sys
import unittest

from distillflow.r40_q01_observation import Dispatch, check_capture

def dh(x): return sha256(x).hexdigest()
BODY=b'PRE:body:'
D=Dispatch("first",BODY,dh(b'auth'),dh(b'tok'),dh(b'render'))
R=Dispatch("retry",BODY,D.authority_sha256,D.tokenizer_sha256,D.renderer_sha256)

def row(d):
    return dict(event=d.event,request_sha256=dh(BODY),authority_sha256=d.authority_sha256,
        tokenizer_sha256=d.tokenizer_sha256,renderer_sha256=d.renderer_sha256,
        spans=[[0,4,"wrapper",1],[4,8,"payload",1],[8,9,"indeterminate",1]],observed_tokens=3)

def observe(rows,captures,dispatches=(D,R),bad_pin=False):
    raw=json.dumps(dict(profile="Q01-OBSERVATION-INTAKE/1",events=rows)).encode()
    return check_capture(dispatches,receipt=raw,observer_pin="0"*64 if bad_pin else dh(raw),
                         received=captures)

CHILD="""
import json, socket
with socket.socket() as s:
    s.bind(('127.0.0.1',0))
    s.listen()
    s.settimeout(5)
    print(s.getsockname()[1],flush=True)
    seen={}
    for key in ('first','retry'):
        c,_=s.accept()
        with c:
            c.settimeout(5)
            buf=bytearray()
            while True:
                chunk=c.recv(1024)
                if not chunk: break
                buf.extend(chunk)
                if len(buf)>1024: raise ValueError('bound')
        seen[key]=buf.hex()
    print(json.dumps(seen),flush=True)
"""

class Observe(unittest.TestCase):
    def test_actual_loopback_join(self):
        with subprocess.Popen([sys.executable,"-B","-I","-c",CHILD],stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE,text=True) as child:
            try:
                port=int(child.stdout.readline())
                for _ in (D,R):
                    with socket.create_connection(("127.0.0.1",port),timeout=5) as s:
                        s.sendall(BODY)
                        s.shutdown(socket.SHUT_WR)
                output,err=child.communicate(timeout=8)
                self.assertEqual(child.returncode,0,err)
            finally:
                if child.poll() is None: child.kill()
        result=observe([row(D),row(D),row(R)],{k:bytes.fromhex(v) for k,v in json.loads(output).items()})
        self.assertEqual(result["observer_reported_total"],6)
        self.assertEqual(result["events"],2)
        self.assertEqual(result["duplicate_observations"],1)
        self.assertFalse(result["native_gate_accepted"])
        self.assertIsNone(result["physical_tokens"])

    def test_tamper_or_unpinned(self):
        self.assertEqual(observe([row(D),row(R)],dict(first=BODY,retry=b"X"+BODY[1:]))["status"],"HOLD")
        self.assertEqual(observe([row(D),row(R)],dict(first=BODY,retry=BODY),bad_pin=True)["status"],"HOLD")

    def test_missing_or_unordered(self):
        for rows in ([row(D)],[row(R),row(D)]):
            self.assertEqual(observe(rows,dict(first=BODY,retry=BODY))["status"],"HOLD")

    def test_inexact_binding_and_duplicate(self):
        for field in ["authority_sha256","tokenizer_sha256","renderer_sha256"]:
            self.assertEqual(observe([row(D),dict(row(R),**{field:"0"*64})],dict(first=BODY,retry=BODY))["status"],"HOLD")
        other=row(D)
        other["spans"][-1][3]=2
        other["observed_tokens"]=4
        self.assertEqual(observe([row(D),other,row(R)],dict(first=BODY,retry=BODY))["status"],"HOLD")

    def test_gap_and_bool_counts(self):
        for test in [[0,3,"wrapper",1],[0,4,"wrapper",True]]:
            other=row(D)
            other["spans"][0]=test
            self.assertEqual(observe([other,row(R)],dict(first=BODY,retry=BODY))["status"],"HOLD")

