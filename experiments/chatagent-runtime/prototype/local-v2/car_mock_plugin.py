"""Offline adapter; the caller and approval must come from a trusted host."""
from dataclasses import dataclass
from hmac import compare_digest
import re
from secrets import token_hex
from threading import Lock
from car_local import Halt, verify_readback

@dataclass(frozen=True)
class ServerContext:
    caller: str
    approved_receipt: tuple[str, str, str] | None = None

class MockPlugin:
    def __init__(self, store, task_id):
        if type(task_id) is not str or not re.fullmatch("[0-9a-f]{32}", task_id):
            raise ValueError("invalid configured task")
        self.store, self.task = store, task_id
        self.phase, self.lock = "queued", Lock()

    def claim_synthetic_task(self, args, *, context):
        return self._dispatch("claim", args, context)

    def run_fixed_test(self, args, *, context):
        return self._dispatch("run", args, context)

    def submit_verifiable_receipt(self, args, *, context):
        return self._dispatch("submit", args, context)

    def _dispatch(self, step, args, ctx):
        def status(code):
            return {"status": code}

        if type(ctx) is not ServerContext or type(ctx.caller) is not str or ctx.caller != self.store.owner:
            return status("not_authorized")
        key = "task_proof" if step == "run" else "result_proof"
        fields = {} if step == "claim" else {"task_id":32, "challenge":64, key:64}
        if (type(args) is not dict or set(args) != set(fields)
            or any(type(args[k]) is not str or len(args[k]) != size
                   or not re.fullmatch("[0-9a-f]+", args[k]) for k,size in fields.items())):
            return status("invalid_arguments")
        with self.lock:
            if self.phase == "unknown":
                return status("unknown_outcome")
            if step == "claim":
                if self.phase != "queued":
                    return status("refused")
                self.challenge, self.task_proof = token_hex(32), token_hex(32)
                self.phase = "unknown"
                try:
                    self._lease = self.store.claim(ctx.caller, self.task)
                except Halt:
                    self.phase = "stopped"
                    return status("refused")
                except Exception:
                    return status("unknown_outcome")
                self.phase = "claimed"
                return {"status":"claimed", "task_id":self.task,
                        "challenge":self.challenge, "task_proof":self.task_proof}
            if self.phase not in (("claimed",) if step=="run" else ("ran","done")):
                return status("refused")
            expected = self.task_proof if step=="run" else self.result_proof
            if (args["task_id"]!=self.task or not compare_digest(args["challenge"],self.challenge)
                or not compare_digest(args[key],expected)):
                return status("refused")
            if step == "run":
                self.result_proof = token_hex(32)
                self.phase = "unknown"
                try:
                    self.result,self._proof = self.store.run(ctx.caller,self.task,self._lease,"fixed_sum_v1")
                except Halt:
                    self.phase = "stopped"
                    return status("refused")
                except Exception:
                    return status("unknown_outcome")
                if type(self.result) is not int or self.result != 10:
                    return status("unknown_outcome")
                self.phase = "ran"
                return {"status":"tested", "task_id":self.task, "challenge":self.challenge,
                        "test_result":self.result, "result_proof":self.result_proof}
            grant = ctx.approved_receipt
            if type(grant) is not tuple or grant != (self.task,self.challenge,self.result_proof):
                return status("confirmation_required")
            was_done = self.phase=="done"
            self.phase = "unknown"
            try:
                receipt = self.store.submit(ctx.caller,self.task,self._lease,self.result,self._proof)
                payload = verify_readback(self.store.path,self.task,receipt)
            except Halt as exc:
                if not was_done and exc.args==("receipt_refused",):
                    self.phase = "stopped"
                    return status("refused")
                return status("unknown_outcome")
            except Exception:
                return status("unknown_outcome")
            self.phase = "done"
            return {"status":"mock_receipt_readback_verified","task_id":self.task,
                    "test_result":payload["result"],"receipt_id":receipt}
