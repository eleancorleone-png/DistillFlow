# P265 — DeepSeek stronger-model resource decision

2026-12-23. Owner selected existing DeepSeek as first supplemental route after P264 (c6f03ad66159b7f05d5a5b1b785cd852c3bc540c). This is a provider choice and read-only research; no new paid API calls, credential use, workflow activation, or G2 acceptance change.

## Actual facts and delta
P247 already evaluated Pro pricing and retained negative results (a989f7cabec070e5903b9d7f58aee88ed968238f); no repeat of those comparisons. Direct read of prior P153 marker at 338f2c64290ac46c6e91f1c51ecaf9a2ce7671a4, long-pilot/approved-marker.json, blob a13040b4db218ccd85ba63d48c73b57e46694d38 verifies model deepseek-flash, output limit 8192, 120 attempt limit, no retry. Old P153 workflow binds the exact historical marker and fixture; do not reuse its activation, approval or secrets without current authorization. P153 did not yield a matched qualifying pair.

Official current model list/price: deepseek-v4-pro serves V4-Pro-0813; deepseek-flash serves updated V4.1-Flash-1214. Both support thinking and tools, 1M context and maximum 384K output. Pro is first candidate for complex text engineering using maximum reasoning effort. Latest Flash has substantial long-horizon agent improvements in supplier-reported tests, but different benchmark versions/harnesses mean neither is proved universally stronger. For actual trial keep one exact observed model/config across arms; no cross-model inference. Actual account availability and returned backend identity not yet verified.

## Conditional implementation requirements
Reuse previously validated typed controller and per-arm sandbox assets; adapt only if a real experiment task or concrete functionality need exists. Prior nonthinking configuration is unsuitable. For tool-bearing Chat Completions, retain returned reasoning in the same arm's private transcript (including preceding turns without tool calls), unmodified and never cross-arm or public archive. Or use Responses protocol with explicit reasoning effort and output ceiling including reasoning; preserve provider response items correctly. No server web tools/paid extensions, no unbounded hidden calls. Local ordinary tools identical across arms except preregistered treatment, validate batches. Record model alias and actual returned model/fingerprint separately; unknown is not imputed. Avoid accidental public leaks of oracle or future input. No old authorization reused.

## Reserve example, not experiment budget or spend
Official Chinese peak tariff Yuan per million tokens: input hit 0.30, input miss 9, output 27; off-peak half. Reprice at actual authorization. Example conservative per-call reserve for peak all-miss 1,048,576 input + 32,768 output = (1,048,576*9+32,768*27)/1,000,000 = 10.32192 CNY. Separate bounding overstates combined context cap. Output limit is illustrative, not frozen: 32K may truncate maximum reasoning; choose suitable limit based on real task, not merely price. No automated retry/concurrency, reserve before send, retain full reserve and stop on ambiguous outcome; release unused reserve only with trustworthy complete usage and fixed pricing/charge boundary. Track reasoning/output, cache-hit/miss, failures, end-to-end time and human burden. Account balance before/after is window-level evidence only if settled and uncontaminated by other charges, topups or grants; otherwise actual billing unknown. Never equate formula estimate with invoice or native Dot C.

## Review / outcome
Independent cold review confirmed model metadata, rates, actual P153 marker and reasoning-history contract; confirmed arithmetic; warned against 32K artificial truncation and universal model ranking. Adopted: task-dependent ceiling, exact model and backend observation, no new paid marker/credential use and no automatic repeat. Design/selection GO, paid execution HOLD. No additional eligible unseen task identified by this narrow resource review. Native C unchanged UNKNOWN, AB and G2 remain HOLD. Next: genuine new task with natural intervention fit and frozen blind isolation/criteria, then adapt only necessary controller capability and present actual bounded trial budget to Owner. This provider choice does not authorize execution and may not be treated as new G2 evidence.

Sources:
- https://api-docs.deepseek.com/zh-cn/quick_start/pricing/
- https://api-docs.deepseek.com/updates/
- https://api-docs.deepseek.com/zh-cn/guides/thinking_mode/
- https://api-docs.deepseek.com/api/create-chat-completion/
- https://api-docs.deepseek.com/api/create-response/
- https://api-docs.deepseek.com/api/list-models/
- https://api-docs.deepseek.com/api/get-user-balance/
