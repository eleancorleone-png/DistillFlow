"""Original-Windows B23 integration; ordinary fixture, no real roles/ETW."""
from pathlib import Path
from hashlib import sha256
import json
import os
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_file_original_custody as fixture
from file_original_custody import assemble_retained_once,RetainedR3
from file_e2_native_b23 import NativeE2B23,Current,MODULE
from file_workflow_r1 import Hold

INSTALL=Path(sys.argv[1]).resolve(strict=True)
DLL_SHA=sys.argv[2]

class Integration(unittest.TestCase):
    def setUp(self):
        class Positive(fixture.OriginalCustody):
            synthetic_file_lost=1
        self.f=Positive()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.enrolled=self.f.enrollment()
        with self.f.holder_port():
            self.retained=RetainedR3(self.enrolled,self.f.query,self.f.anchor()).finish_after_stop(
                self.f.stopped,self.f.header)
        self.assertIsNotNone(self.retained)
        self.args=self.f.transact(separate_receiver=True)
        self.context=(self.enrolled.run,self.enrolled.context,self.retained.returned_pin())
        self.verify=self.args.pop("verify")
        o=self.f.ref.original
        self.bound=o.attempt+o.generation+o.lease

    def use(self,read,authority,*,observer_sig=None,previous=None):
        class FixtureAssembly:
            def __init__(other, install):
                if install is not None:
                    raise AssertionError("not a real E2 signer installation")
                other._verify=self.verify
        b=previous if previous is not None else NativeE2B23(INSTALL,DLL_SHA,self.context,authority)
        args=dict(self.args)
        if observer_sig is not None:
            args["observer_sig"]=observer_sig
        with patch("file_original_custody.CustodyAssembler",FixtureAssembly),              patch.object(read,"read",side_effect=AssertionError("B23 must not read a second time through Python")):
            return assemble_retained_once(read,None,**args,admitted=self.enrolled,
                retained=self.retained,authenticated_returned_pin=self.retained.returned_pin(),observer_b23=b)

    def authority(self, calls, *, stop=None, altered_tail=False):
        intended=(self.bound[:-1]+bytes([self.bound[-1]^1])) if altered_tail else self.bound
        def current(phase, payload, context):
            calls.append((phase,payload))
            if context!=self.context or payload[:96]!=intended or phase==stop:
                return Current.HOLD
            return Current.VERIFIED_CURRENT_WITH_EFFECT_ORDER
        return current

    def test_b23_bundle_same_eof_one_read(self):
        read=self.f.held_reader()
        calls=[]
        self.assertEqual(self.use(read,self.authority(calls)).bundle,self.f.expected_bundle)
        self.assertTrue(read.closed)
        self.assertEqual([p for p,_ in calls],[0,1,2])
        self.assertTrue(all(w[:96]==self.bound for _,w in calls))
        self.assertEqual(os.lseek(self.f.fd,0,os.SEEK_CUR),5)

    def test_wrong_signature_no_phase(self):
        read=self.f.held_reader()
        calls=[]
        with self.assertRaisesRegex(Hold,"E2_ORIGINAL_OBSERVATION"):
            self.use(read,self.authority(calls),observer_sig=b"x"*64)
        self.assertEqual(calls,[])
        self.assertTrue(read.closed)

    def test_full_scope_pin_not_a_truncated_label(self):
        read=self.f.held_reader()
        calls=[]
        with self.assertRaisesRegex(Hold,"B23_READ_OR_CURRENT"):
            self.use(read,self.authority(calls,altered_tail=True))
        self.assertEqual([p for p,_ in calls],[0])
        self.assertEqual(calls[0][1][:96],self.bound)
        self.assertTrue(read.closed)

    def test_after_veto_no_bundle_and_no_fallback(self):
        read=self.f.held_reader()
        calls=[]
        with self.assertRaisesRegex(Hold,"B23_READ_OR_CURRENT"):
            self.use(read,self.authority(calls,stop=2))
        self.assertEqual([p for p,_ in calls],[0,1,2])
        self.assertTrue(read.closed)

    def test_stale_bridge_instance_cannot_start_again(self):
        calls=[]
        auth=self.authority(calls)
        b=NativeE2B23(INSTALL,DLL_SHA,self.context,auth)
        self.use(self.f.held_reader(),auth,previous=b)
        read=self.f.held_reader()
        with self.assertRaisesRegex(Hold,"B23_PROVIDED_INSTANCE_SPENT"):
            self.use(read,auth,previous=b)
        self.assertEqual([p for p,_ in calls],[0,1,2])
        self.assertTrue(read.closed)

    def test_unbound_r3_context_no_phase(self):
        calls=[]
        auth=self.authority(calls)
        b=NativeE2B23(INSTALL,DLL_SHA,(self.context[0],self.context[1],b"x"*32),auth)
        read=self.f.held_reader()
        with self.assertRaisesRegex(Hold,"B23_R3_RUN_CONTEXT_MISMATCH"):
            self.use(read,auth,previous=b)
        self.assertEqual(calls,[])
        self.assertTrue(read.closed)

    def test_exact_binary_pin(self):
        with self.assertRaisesRegex(Hold,"COMPONENT_PIN_MISMATCH"):
            NativeE2B23(INSTALL,"0"*64,self.context,lambda *_: Current.HOLD)
        self.assertEqual(sha256((INSTALL/MODULE).read_bytes()).hexdigest(),DLL_SHA)

if __name__=="__main__":
    outcome=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Integration))
    if not outcome.wasSuccessful():
        raise SystemExit(1)
    print(json.dumps({"runtime":"WINDOWS","fixture_only":True,"tests":outcome.testsRun,
                      "same_e2_bundle":True,"no_python_fallback":True,"authoritative_roles":False,
                      "released":False,"accepted":False},sort_keys=True))
