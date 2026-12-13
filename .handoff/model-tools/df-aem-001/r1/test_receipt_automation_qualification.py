from dataclasses import replace
import unittest
from receipt_automation_qualification import Observation,classify

BASE = Observation('chat_native_tool','automatic','task','event','event',
                   'a'*64,'a'*64,True,True,True,True,True,True,0,False,True)

class QualificationTests(unittest.TestCase):
 def test_positive_is_bounded(self):
  x=classify(BASE)
  self.assertEqual(x['status'],'unattended_observed')
  self.assertFalse(x['production_release_authorized'])
  self.assertFalse(x['task_closed'])
 def test_same_exact_attempt(self):
  for args in (dict(target_event='other'),dict(target_digest='b'*64)):
   self.assertEqual(classify(replace(BASE,**args))['status'],'hold')
 def test_no_synthetic_promotions(self):
  for expected,args in [('synthetic_only',dict(live=False)),
                        ('coordinator_mediated',dict(mode='coordinator_relay')),
                        ('bounded_automatic',dict(mode='car_same_host')),
                        ('bounded_automatic',dict(mode='local_worker'))]:
   self.assertEqual(classify(replace(BASE,**args))['status'],expected)
 def test_human_actions_and_approval_distinct(self):
  for expected,args in [('manual_handoff',dict(human_actions_after_event=1)),
                        ('automatic_after_interactive_start',dict(approval_during_event=True)),
                        ('automatic_after_interactive_start',dict(trigger='interactive')),
                        ('live_verified_limited',dict(trigger='unverified')),
                        ('live_verified_limited',dict(trigger='unverified',approval_during_event=True)),
                        ('live_verified_limited',dict(mode='local_worker',trigger='unverified')),
                        ('live_verified_limited',dict(ack_verified=False))]:
   self.assertEqual(classify(replace(BASE,**args))['status'],expected)
 def test_requires_private_readback_identity_and_durability(self):
  for expected,args in [('hold',dict(private_store=False)),('hold',dict(readback=False)),
                        ('hold',dict(source_identity_verified=False)),
                        ('live_verified_limited',dict(restart_verified=False)),
                        ('live_verified_limited',dict(durable_target_verified=False))]:
   self.assertEqual(classify(replace(BASE,**args))['status'],expected)
 def test_reject_invalid_not_python_truthiness(self):
  for args in (dict(human_actions_after_event=False),dict(readback=1),dict(mode=[]),
               dict(source_digest='wrong')):
   self.assertEqual(classify(replace(BASE,**args))['status'],'hold')

if __name__=='__main__':
 unittest.main()
