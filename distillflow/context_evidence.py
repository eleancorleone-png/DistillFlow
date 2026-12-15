"""Read-only logical source-to-request evidence for the current Personal SDK.

This reconstructs the bytes from a retained authorized Q02 view and binds them
to a previously persisted DeepSeek receipt. It is instrumentation/replay of
logical bytes, not an independent physical I/O trace, and it sends no request.
Opaque digests are not anonymization. Publish only independently approved data.
"""
import json

from ._ollama import InferenceError, digest, require, wire
from .deepseek import DeepSeek, _chat_payload
from .local_context import LocalContext
from .usage_reconciliation import reconcile_usage


def _occurrences(rows):
    """Added vs repeated logical bytes per exact source label/snapshot/variant."""
    previous={}
    total=0
    for row in rows:
        key=(row["label_sha256"],row["snapshot_sha256"],row["version"])
        before=previous.get(key,[])
        lo=row["source_start"]
        hi=row["source_end"]
        overlap=sum(max(0,min(hi,b)-max(lo,a)) for a,b in before)
        merged=[]
        for a,b in sorted([*before,[lo,hi]]):
            if merged and a<=merged[-1][1]:
                merged[-1][1]=max(b,merged[-1][1])
            else:
                merged.append([a,b])
        previous[key]=merged
        row["repeated_logical_bytes_within_request"]=overlap
        row["first_logical_bytes_within_request"]=hi-lo-overlap
        total+=overlap
    return total


def _coordinate_reads(view, task, selection, payload):
    """Verify coordinates against the exact existing adapter's reconstructed prompt.

    This is a second bounded lookup of already-retained logical bytes on the
    immutable Q02 view, not a live file read or a second send.
    """
    message, = json.loads(payload)["messages"]
    require(message["role"] == "user", "PROMPT_ROLE")
    prompt=message["content"].encode("utf-8")
    out=[]
    cursor=0
    for part in selection:
        label, offset, length=part[:3]
        previous=part[3] if len(part)==4 else False
        version="previous" if previous else "current"
        header=f"--- {label} ({version}, byte {offset}) ---\n".encode("utf-8")
        piece=view.read(label,offset=offset,length=length,previous=previous)
        data=piece["data"]
        start=cursor+len(header)
        end=start+len(data)
        require(len(data)==length and piece["sha256"]==digest(data)
                and prompt[cursor:start]==header and prompt[start:end]==data
                and prompt[end:end+1]==b"\n", "LOGICAL_SPLICE")
        out.append(dict(ordinal=len(out),label_sha256=digest(label.encode("utf-8")),
                        snapshot_sha256=digest(wire(piece["snapshot"])),version=version,
                        source_start=offset,source_end=offset+length,
                        prompt_byte_start=start,prompt_byte_end=end,piece_sha256=piece["sha256"]))
        cursor=end+1
    tail=(b"--- Task ---\n" if selection else b"")+task.encode("utf-8")
    require(prompt[cursor:]==tail, "LOGICAL_TAIL")
    return out


def usage_evidence(provider, attempt, receipt):
    try:
        report = reconcile_usage(provider, attempt_ids=(attempt,))
    except InferenceError:
        return dict(status="HOLD", complete=False, reason="CAMPAIGN_UNREADABLE",
                    totals=None, tariff_cny=None,
                    actual_bill_cny=None, authorized_dispatch=False), False
    # A second read transaction must independently name the same receipt, not a
    # different row that happens to carry the same counters. No role is claimed
    # to be a second independent attestation: both reads use the current DB.
    entry, = report["attempts"]
    keys = ("attempt_id", "project_sha256", "task_sha256", "manifest_sha256",
            "selection_sha256", "settings_sha256", "prompt_sha256", "request_sha256",
            "provider_id_sha256", "response_sha256", "result_sha256", "model", "finish", "usage")
    bound = (receipt.get("status") == "COMPLETE"
             and type(receipt.get("generate_requests")) is int and receipt["generate_requests"] == 1
             and report["complete"] is True and report["status"] == "COMPLETE"
             and entry["status"] == "COMPLETE"
             and type(entry.get("tariff_cny")) is dict
             and receipt.get("priced_cny") == dict(entry["tariff_cny"], actual=None)
             and all(k in entry and k in receipt for k in keys)
             and wire({k: entry[k] for k in keys}) == wire({k: receipt[k] for k in keys}))
    if report["complete"] and not bound:
        # Do not export counters from a different, otherwise complete read.
        return dict(status="HOLD", complete=False, reason="USAGE_RECEIPT_MISMATCH",
                    totals=None, tariff_cny=None, actual_bill_cny=None,
                    authorized_dispatch=False), False
    return report, bound


def reconcile_context(provider, view, *, attempt_id, task, selection, model="deepseek-flash",
                      max_tokens=1536, json_output=True, thinking=True, expected_receipt=None,
                      with_usage=False):
    """Verify exact read/selection/prompt/request binding or reject with no effect.

    With with_usage=True, the combined report additionally requires unique
    campaign attribution bound to this same receipt. Without it,
    'complete' requires one completed provider report bound to the retained
    snapshot and exact reconstructed bytes; it does not assert model success,
    complete context outside the selection, physical Token attribution, or
    settled costs. UNKNOWN preserves unknown request count and authority.
    """
    require(type(with_usage) is bool and type(provider) is DeepSeek and type(view) is LocalContext and
            provider._installation==view._installation and view._views is not None,
            "CONTEXT_EVIDENCE_SCOPE")
    stored=provider.reconcile(attempt_id,receipt=expected_receipt)
    payload, facts=_chat_payload(view,task,selection,model,max_tokens,json_output,thinking)
    require(all(stored.get(k)==v and type(stored.get(k)) is type(v) for k,v in facts.items())
            and facts["request_sha256"]==digest(payload), "LOGICAL_REQUEST_BINDING")
    outcomes={"APPROVED":("APPROVED_NOT_DISPATCHED",0),
              "UNKNOWN":("HOLD_UNCERTAIN_SEND",None),
              "COMPLETE":("BOUND_TO_PROVIDER_COMPLETION",1)}
    state=stored.get("status")
    require(state in outcomes,"ATTEMPT_STATE")
    status, count=outcomes[state]
    require(stored.get("generate_requests")==count and type(stored.get("generate_requests")) is type(count),
            "ATTEMPT_COUNT")
    observations=_coordinate_reads(view,task,selection,payload)
    # This counts repeated logical coordinates in this one reconstructed
    # request. It is neither provider cache detection nor a cross-turn cache.
    repeats=_occurrences(observations)
    result = {"profile":"DF.W07.LOGICAL-READ-SEND-BINDING/1.0","status":status,"complete":state=="COMPLETE",
            "state":state,"provider_requests":count,"attempt_id":attempt_id,
            "binding":facts,"coordinate_sha256":digest(wire(observations)),
            "logical_reads":observations,"logical_bytes":facts["context_bytes"],
            "repeated_logical_bytes_within_request":repeats,
            "observed_read_kind":"RECONSTRUCTED_FROM_RETAINED_Q02_VIEW",
            "provider_finish":stored.get("finish"),"provider_raw_result_sha256":stored.get("result_sha256"),
            "independent_physical_io":None,"source_token_allocation":None,"actual_bill_cny":None,
            "authorized_dispatch":False,"unselected_sources":"UNKNOWN"}
    if not with_usage:
        return result
    if (stored.get("model") != model or type(stored.get("max_tokens")) is not int
            or stored["max_tokens"] != max_tokens):
        usage = dict(status="HOLD", complete=False, reason="RECONSTRUCTED_SETTINGS_MISMATCH",
                     totals=None, tariff_cny=None, actual_bill_cny=None,
                     authorized_dispatch=False)
        bound = False
    else:
        usage, bound = usage_evidence(provider, attempt_id, stored)
    status = ("HOLD_USAGE_RECONCILIATION" if result["complete"] and not bound
              else result["status"])
    return dict(result, status=status, complete=result["complete"] and bound,
                context_evidence_status=result["status"],
                context_evidence_complete=result["complete"],
                usage_evidence=usage, usage_receipt_binding=bound)
