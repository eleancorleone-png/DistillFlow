"""Offline host rules. None means no model-visible frame, not JSON null."""
from threading import Lock
from car_chat_budget import OneChat, packed

RECIPES = {
    "none": ("claim_synthetic_task", (), "claim_one_registered_synthetic_task"),
    "claimed": ("run_fixed_test", ("task_id","challenge","task_proof"), "copy_from_claim"),
    "tested": ("submit_verifiable_receipt", ("task_id","challenge","result_proof"), "task_and_challenge_from_claim_proof_from_test"),
}
WRITE = "submit_verifiable_receipt"

class GuidedChat(OneChat):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.guide_lock = Lock()
        self.guide_delivered = set()
        self.expected = {}

    def guide(self, *, context):
        """Emit at most one compact recipe per phase and debit its bytes."""
        if not self._auth(context):
            return None
        with self.guide_lock, self.lock:
            if self.stop or self.last_step not in RECIPES or self.last_step in self.guide_delivered:
                return None
            name, fields, provenance = RECIPES[self.last_step]
            packet = {"tool":name,"fields":fields,"argument_source":provenance,
                      "state_mutating":True,"receipt_write":name==WRITE,"retry":False}
            n = len(packed(packet))
            if self.used+n > self.total-self.reserve:
                self.stop = "budget_checkpoint"
                return self._packet_once()
            self.used += n
            self.guide_delivered.add(self.last_step)
            return packet

    def dispatch(self, name, args, *, context):
        if not self._auth(context):
            return None
        with self.guide_lock:
            if self.stop:
                return None
            row = RECIPES.get(self.last_step)
            if not row or name!=row[0] or type(args) is not dict or args!=self.expected:
                return None
            r = super().dispatch(name,args,context=context)
            if r and r.get("status")=="claimed":
                self.expected = {k:r[k] for k in ("task_id","challenge","task_proof")}
            elif r and r.get("status")=="tested":
                self.expected = {"task_id":args["task_id"],"challenge":args["challenge"],
                                 "result_proof":r["result_proof"]}
            return r
