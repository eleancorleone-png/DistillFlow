"""Offline single-chat budget wrapper for the synthetic CAR mock. No network or live plugin."""
import json
import re
from threading import Lock

from car_mock_plugin import ServerContext

TOOLS = {"claim_synthetic_task": frozenset(),
         "run_fixed_test": frozenset({"task_id","challenge","task_proof"}),
         "submit_verifiable_receipt": frozenset({"task_id","challenge","result_proof"})}
ALLOWED_STATUSES = {"claim_synthetic_task":{"claimed"},
                    "run_fixed_test":{"tested"},
                    "submit_verifiable_receipt":{"mock_receipt_readback_verified"}}
RESULT_FIELDS = {"claimed":{"status","task_id","challenge","task_proof"},
                 "tested":{"status","task_id","challenge","test_result","result_proof"},
                 "mock_receipt_readback_verified":{"status","task_id","test_result","receipt_id"}}
STOP_STATUSES={"invalid_arguments","not_authorized","refused","confirmation_required"}
HEXLEN = {"task_id":32,"challenge":64,"task_proof":64,"result_proof":64}

def packed(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("utf-8")

def hexd(v,n):
    return type(v) is str and len(v)==n and re.fullmatch("[0-9a-f]+",v) is not None

class OneChat:
    """Tracks only the bounded tool IO it sees, not the platform's context/token count."""
    reserve = 768
    expected_min_output_reservation = 384
    scope = "single_synthetic_sum_only"

    def __init__(self, plugin, source_sha256, *, calls=4, total_bytes=3072,
                 output_bytes=384, start_packet_bytes=0):
        limits = (calls,total_bytes,output_bytes,start_packet_bytes)
        if (any(type(x) is not int for x in limits) or not 1 <= calls <= 64
                or not self.expected_min_output_reservation <= output_bytes <= 8192
                or not self.reserve < total_bytes <= 65536
                or not 0 <= start_packet_bytes <= total_bytes-self.reserve
                or not hexd(source_sha256,64) or not hexd(plugin.task,32)):
            raise ValueError("invalid session configuration")
        self.plugin, self.source_sha256 = plugin, source_sha256
        self.calls, self.used = 0, start_packet_bytes
        self.max_calls, self.total, self.output = calls,total_bytes,output_bytes
        self.lock, self.last_step = Lock(), "none"
        self.stop, self.receipt = None, None
        self.control_emitted = False

    def _auth(self, ctx):
        return type(ctx) is ServerContext and type(ctx.caller) is str and ctx.caller == self.plugin.store.owner

    def checkpoint(self, *, context):
        if not self._auth(context):
            return None  # Suppress model frame; host may log privately.
        with self.lock:
            if not self.stop:
                self.stop = "model_checkpoint"
            return self._packet_once()

    def _packet_once(self):
        if self.control_emitted:
            return None
        self.control_emitted = True
        return self._packet()

    def _packet(self):
        # Don't trust model-supplied state. This control packet contains no challenge, grant, or proof.
        if self.stop == "hold_unknown":
            next_action = "reconcile_read_only_do_not_repeat"
        elif self.receipt:
            next_action = "verify_persisted_receipt_read_only"
        elif self.last_step == "none":
            next_action = "operator_may_start_new_chat_after_state_check"
        else:
            next_action = "operator_review_existing_attempt_do_not_restart"
        p = {"status":self.stop, "scope":self.scope, "task_id":self.plugin.task,
             "source_sha256":self.source_sha256,"last_validated_step":self.last_step,
             "receipt_sha256":self.receipt,"next_action":next_action,
             "usage_basis":"bounded_visible_tool_io_bytes_not_platform_tokens",
             "tool_calls_admitted":self.calls,"visible_io_bytes_conservative":self.used}
        if len(packed(p))>self.reserve:
            return {"status":"hold_unknown","next_action":"reconcile_read_only_do_not_repeat"}
        return p

    def dispatch(self, name, args, *, context):
        if not self._auth(context):
            return None  # Suppress model frame; host may log privately.
        with self.lock:
            if self.stop:
                return self._packet_once()
            if (type(name) is not str or name not in TOOLS or type(args) is not dict
                or len(args)!=len(TOOLS[name]) or set(args)!=TOOLS[name]
                or any(not hexd(v, HEXLEN[k]) for k,v in args.items())):
                return None  # Suppress malformed-input frame.
            size = len(packed({"name":name,"args":args}))
            if self.calls >= self.max_calls or self.used+size+self.output > self.total-self.reserve:
                self.stop = "budget_checkpoint"
                return self._packet_once()
            self.calls += 1
            self.used += size
            try:
                result = getattr(self.plugin,name)(args,context=context)
                kind = result.get("status")
                n = len(packed(result))
                if n>self.output or (kind not in ALLOWED_STATUSES[name] and kind not in STOP_STATUSES):
                    raise ValueError("uncertain dispatch")
                fields = RESULT_FIELDS.get(kind,{"status"})
                if type(result) is not dict or set(result)!=fields:
                    raise ValueError("malformed result")
                if kind in ALLOWED_STATUSES[name]:
                    if (result["task_id"]!=self.plugin.task
                        or any(not hexd(v,HEXLEN[k]) for k,v in result.items() if k in HEXLEN)
                        or ("test_result" in result and (type(result["test_result"]) is not int or result["test_result"]!=10))
                        or ("challenge" in args and result.get("challenge",args["challenge"])!=args["challenge"])):
                        raise ValueError("mismatched result")
                if kind=="mock_receipt_readback_verified":
                    if not hexd(result.get("receipt_id"),64) or name!="submit_verifiable_receipt":
                        raise ValueError("mismatched receipt")
                    self.receipt=result["receipt_id"]
            except Exception:
                self.used += self.output
                self.stop="hold_unknown"
                return self._packet_once()
            self.used += n
            if kind in ALLOWED_STATUSES[name]:
                self.last_step = kind
            if kind in STOP_STATUSES:
                self.stop = kind
                return self._packet_once()
            if self.receipt:
                self.stop = "completed"
            return result
