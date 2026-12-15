# R33 · 本机真实模型用量

适用于受信 Windows 操作员、现行 FILE / Q02、已有明确授权并固定摘要的本机 Ollama GGUF 模型。产品不自动启动服务、不下载、不读凭据，也不调用云端。发行外的进程，本机操作者应明确关闭云功能和确保可信回环进程 / 本地模型。不以仅有 HTTP 200 证明授权身份。

```python
from distillflow import LocalInference
sdk = LocalInference.initialize(new_absolute_sqlite_path, installation=retained_file_pin)
# Existing trusted ledger: LocalInference.open(path, installation=retained_file_pin)
approval = sdk.approve_new(view, task=task_text, selection=chosen_slices,
    model=approved_local_tag, artifact_sha256=local_tags_digest, port=loopback_port,
    num_ctx=4096, num_predict=160, timeout=240, fixture=False)
attempt = approval.attempt_id  # retain before dispatch
result = sdk.generate(approval)  # once, no automatic retry
receipt = sdk.reconcile(attempt)  # durable read-only history; no dispatch
```

Before calling generate, operator legitimately approves exact task and explicit authored context. The installation must match the authorized context. Settings use native model template, thinking disabled, explicit bounded context, truncation/shift disabled, and zero keepalive; no request-level accounting can guarantee identical tail latency, actual energy, or effective interpretation of each byte. On failure/unknown, retain attempt and reconcile only, never use a fresh ID as a retry. The receipt keeps hashes and durable result facts, not task/response plaintext; receipt lost is not recoverable answer text. A known restored ledger must not be used to dispatch an old task. This is not a durable external antirollback guarantee.

Token observation is provider-reported actual local `prompt_eval_count` and `eval_count` for completed requests. Available cache detail is a subset; missing cache or reasoning remains null. Pre-dispatch estimates, logical bytes, qualified usage and observed request count (unknown on ambiguous dispatch) are separate. Fee evidence supplied to the accountant remains unverified; USD rate computation is a separate illustrative public rate input, not a wallet charge. Local API fees do not apply; this does not equal zero energy or end-to-end cost. Proven quality plus reduced absolute Tokens is distinct from overall net benefit, which remains unset without matching cost evidence. Read `benchmarks/r33.py` for the exact controlled public code task and deterministic output grading.

For tasks whose output contract is JSON, explicitly opt in with `json_output=True` at approval. This adds Ollama's JSON grammar Boolean option as `format: 'json'` to the wire request; it does not alter the prompt or supply an answer. Do not compare a plain arm with a JSON-mode arm. Keep first failures, and do not redispatch an unresolved attempt.
