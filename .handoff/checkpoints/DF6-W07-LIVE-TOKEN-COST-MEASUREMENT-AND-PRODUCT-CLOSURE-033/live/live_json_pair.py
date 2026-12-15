"""Local paired host validation. Never retries, and retains each attempt."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter_ns


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("product", type=Path)
    ap.add_argument("scratch", type=Path)
    ap.add_argument("port", type=int)
    ap.add_argument("artifact_sha256")
    opt = ap.parse_args()
    sys.path.insert(0, str(opt.product))
    import distillflow._ollama as provider
    from benchmarks.r33 import benchmark_case, grade
    from distillflow import LocalInference
    scratch = opt.scratch
    if (scratch / "summary.json").exists():
        raise RuntimeError("provide a fresh isolated scratch; no repeat")
    sends = []
    original = provider._http
    def observe(port, deadline, path, body=None):
        if path != "/api/generate":
            return original(port, deadline, path, body)
        if type(body) is not bytes or len(sends) >= 2:
            raise RuntimeError("unexpected extra request")
        seq = len(sends) + 1
        sends.append(seq)
        save(scratch / f"wire-{seq}.json", {
             "method": "POST", "path": path, "body_base64": base64.b64encode(body).decode(),
             "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()})
        raw_parts = []
        original_digest = provider.digest
        def capture(raw):
            raw_parts.append(raw)
            return original_digest(raw)
        provider.digest = capture
        try:
            data, sha = original(port, deadline, path, body)
        finally:
            provider.digest = original_digest
        assert len(raw_parts) == 1 and original_digest(raw_parts[0]) == sha
        save(scratch / f"provider-{seq}.json", {"payload": data, "raw_response_sha256": sha,
             "raw_body_base64": base64.b64encode(raw_parts[0]).decode()})
        return data, sha
    provider._http = observe
    report = {"scope":"original Windows local Ollama synthetic coding task; request/response observed without altering adapter",
              "model":"qwen3:4b", "provider_tag_digest":opt.artifact_sha256,
              "output_mode":"json_grammar","arm_order":["original","optimized"],"arms":{}, "bill_actual":None}
    try:
        start = perf_counter_ns()
        with benchmark_case(scratch=scratch) as (view, pin, pair):
            report["local_shared_prepare_wall_ns"] = perf_counter_ns() - start
            report["benchmark_manifest"] = pair.get("manifest_sha256")
            report["offline_benchmark_timing"] = pair.get("local_preparation")
            sdk = LocalInference.initialize(scratch / "inference.sqlite3", installation=pin)
            for arm in report["arm_order"]:
                t = perf_counter_ns()
                approval = sdk.approve_new(view, task=pair["task"], selection=pair["arms"][arm]["selection"],
                            model=report["model"],artifact_sha256=opt.artifact_sha256,port=opt.port,
                            num_ctx=4096,num_predict=160,timeout=240,fixture=False,json_output=True)
                a = {"attempt_id":approval.attempt_id,
                     "approval_wall_ns":perf_counter_ns()-t,
                     "approved_payload_sha256":hashlib.sha256(approval.payload).hexdigest()}
                report["arms"][arm] = a
                save(scratch / "summary.json",report)
                try:
                    got = sdk.generate(approval)
                    a["receipt"] = got["receipt"]
                    a["answer"] = got["response"]
                    a["quality_pass"] = grade(got["response"]) if type(got["response"]) is str else None
                    a["read_only_reconcile_exact"] = sdk.reconcile(
                        approval.attempt_id, receipt=got["receipt"]) == got["receipt"]
                except Exception as ex:
                    a["failure"] = type(ex).__name__ + ": " + str(ex)
                    a["read_only_status"] = sdk.reconcile(approval.attempt_id)
                save(scratch / "summary.json",report)
            p,q = (report["arms"][arm] for arm in report["arm_order"])
            if all(type(a.get("quality_pass")) is bool for a in (p,q)):
                report["comparison"] = sdk.compare(p["attempt_id"],q["attempt_id"],
                    evaluator="inventory-boundary-v1",quality=(p["quality_pass"],q["quality_pass"]))
    except Exception as ex:
        report["run_failure"] = type(ex).__name__ + ": " + str(ex)
    finally:
        provider._http = original
        report["generate_invocations_observed"] = len(sends)
        save(scratch / "summary.json",report)
        print(json.dumps(report,ensure_ascii=True,sort_keys=True))
    return 0 if ("run_failure" not in report and len(sends)==2 and
                 all(a.get("read_only_reconcile_exact") for a in report["arms"].values())) else 2


if __name__ == "__main__":
    sys.exit(main())
