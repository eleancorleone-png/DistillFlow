---
id: DF-RESEARCH-001
revision: R1
date: 2026-12-12
status: public_working_draft_not_peer_reviewed
engineering_acceptance: pending
novelty_verified: false
submission_authorized: false
---

# Beyond Token Counting: Independently Verifiable Attribution of Redundant Context Transfers in LLM Agent Systems

**超越 Token 计数：大语言模型代理系统中冗余上下文传输的独立可验证归因方法**

Author: Independent researcher (name, affiliation and ORCID to be confirmed by the owner before submission).

## Abstract (working draft)

Token savings in LLM agent workflows are often expressed as aggregate counts. Such counts do not, on their own, distinguish avoidable retransmission from necessary follow-up, verified reuse, or absent observations. We propose an evidence-bound measurement protocol that separates actual serialized payload transfer from logical reuse and provider billing, attributes observed token occurrences to verified source extents and prior effective coverage, and withholds qualified improvement claims when evidence is incomplete or conflicting. The protocol specifies independent measurement authority, conservation of observed totals, explicit unknown states, comparable task pairs and quality gates. DistillFlow W07 provides a static design and limited controlled Windows experiments. Existing records report detection of omitted events, attribution conflicts and collector overflow in bounded fixtures; full operational independence and native source/event correlation remain unqualified. No production savings or general effectiveness are claimed. Future evaluation will compare conventional counters and instrumented baselines against the proposed protocol under controlled faults and matched workloads.

## 1. Introduction

Agent systems may repeat source content across requests or agents. Compression, caching and context-sharing reduce different kinds of cost, and an improvement in one metric need not imply an improvement in another. A system that reports its own reduction can omit events, double count reuse, conflate cached billing with transmitted payload, or label necessary follow-up as redundancy. This paper asks how a reduction claim can be supported by independently collected evidence rather than candidate self-report.

Candidate contributions (not certified novel):
1. An evidence-bound decomposition of measured transfers, with explicit separation of logical reuse, actual wrapper cost and avoidable repeat.
2. A provenance and completeness contract for source revision, source ranges, receiver, authority epoch, ordering and token occurrence attribution.
3. An abstaining comparison protocol retaining verified subtotals while refusing unsupported improvement.
4. A reproducible evaluation of detection coverage and overhead against conventional measurement approaches (planned, not completed).

## 2. Related work (initial screening, not systematic)

- LLMLingua and LLMLingua-2 optimize prompt compression; LongLLMLingua studies long-context compression and quality/latency. They motivate measuring efficiency without conflating it with task correctness [1–3].
- Total Cost of Agency proposes decomposition and direct token attribution for memory injection [4]. This is close prior work; compare its exact definitions, assumptions and evidence independence before asserting any novelty.
- KVCOMM and CacheGen address reuse or transport of KV states [5–6]. Their computation/representation savings must not be confused with serialized input transfer counts.
- OpenTelemetry GenAI conventions expose usage and cache metrics [7]. Provider usage is useful for reconciliation, but our proposed transfer boundary is a distinct measurement target.
- ETW provides event collection and loss statistics [8]. These are established mechanisms, not a new contribution.
- CapChain addresses capability-based controls and verifiable provenance [9]. Compare threat models and enforcement/custody assumptions.

See RELATED_WORK.md for links and comparison questions. No universal first-of-kind claim is justified.

## 3. Definitions and threat model

For registered arm a and measurement boundary b, let E(a,b) be the independently observed event inventory. Each event e binds run, arm, task, meter, boundary, observed payload digest, tokenizer/renderer revision and an authoritative event identifier. Distinguish true repeated transmissions from duplicated observations. Read and send domains remain separate; no arbitrary cross-boundary sum is reported as model input usage. Locally tokenized serialized plaintext is not necessarily provider-internal model-consumed or billable tokens.

A source occurrence binds the exact source revision, byte interval, receiver, applicable ACL epoch and order. Effective coverage U is the union of previously verified, currently valid source intervals for the same receiver and scope. For current source interval S, the overlap S ∩ U is a candidate repeat; necessity, authorization and first-match rules must also be satisfied. Non-overlap alone is insufficient to prove necessary follow-up. Reference wrappers are physically measured, while referenced content not retransmitted is excluded from new physical transfer.

Threats considered: accidental or candidate-controlled omission, duplicated records, inconsistent classifications, stale or revoked source access, ambiguous ordering, telemetry loss, wrong tokenizer/renderer, and inappropriate comparison. Trust assumptions (OS, observer custody, independent registrar, measurement path coverage) must be explicit. No defense against an arbitrary compromised kernel or provider is asserted.

## 4. Proposed protocol

For a fully observed event or complete arm at a single registered boundary:

T_physical = T_initial + T_reuse_wrapper + T_avoidable_repeat + T_necessary_followup + T_unknown.

Allocate full-payload tokenizer occurrences exactly once. Independent tokenization of fragments is not assumed additive; source byte lengths are not token counts. Where attribution cannot be established, retain measured totals and represent affected classifications as unknown. When physical inventory is incomplete, complete total is null and known subtotal remains available.

Independent registrar seals comparison identity and scope; source observer records actual access and lifecycle; send observer records authorized plaintext at the registered boundary; independent ledger reconciles evidence and candidate disclosures. Candidate self-reports and provider usage do not substitute for independent inventory. Clock mapping uncertainty and process/file lifecycle identity constrain event joins.

Qualified repeat reduction is the reference arm's avoidable repeat count/token count minus the candidate's corresponding measures, only for an eligible, comparable, quality-passed pair with complete required evidence and no higher-precedence failure. Unqualified arithmetic diagnostics cannot be presented as qualified reduction. The authoritative R3/R4 contracts, not this summary, control exact predicates and precedence.

## 5. Implementation and evidence (as of 2026-12-10)

The project archive records static integration of R3 plus R4 with 9/9 patch operations resolved, 15/15 previously approved targeted static witnesses, 20 historical case mappings preserved, no weakened original oracle. Runtime execution for that integration was not run.

A bounded runtime qualification receipt reports 3 matched synthetic TCP sends, 32 WordPiece serialized occurrences (ASCII JSON fixture), successful detection of withheld observations, forced replay queue overflow and candidate reconciliation conflicts. A withheld-send control retained a known subtotal of 21 and left the qualified total and qualified repeat delta null. An independently measured fixture total of 32 was preserved in a candidate conflict control. These are archived fixture observations, not product benchmarks and not independent reruns performed for this manuscript.

The Dec 9 scoped preflight records Q01 no dispatch, Q02 historical ETL replay with zero target kernel events, and Q04 a native Ed25519 public-vector test only. Q03 activation was separately held after cold review. All four runtime qualification lanes remain without documented full acceptance in the inspected snapshot. See EVIDENCE.md. Do not conflate these records with W07 formal acceptance or M6/product experiments.

### 5.1. December 11–12 evidence increment (R1)

The following bounded findings are drawn from pinned public archive records E09–E16; this manuscript update did not rerun them. They extend, rather than replace, the historical R0 observations.

- Q01: independent offline replay of four synthetic render/token cases checked contiguous byte coverage and typed token vectors. Three cases had 185 UTF-8 bytes and 39 ordered tokens; the history case had 276 bytes and 56 tokens. A same-count token-ID substitution changed the digest. This supports exact occurrence binding in the tested reference path, not actual runner consumption or native send/receive qualification (E09).
- Q02: a reported original-Windows dry read of a synthetic 4096-byte fixture requested 8192 bytes at offset 3072 and returned 1024, using one held handle. This is caller-reported native behavior, without independent ETW or same-attempt terminal evidence. Separately, a cold synthetic counterexample exposed a false match when trace and workload identities coincided; the revised intake rejected before invoking the reader (40/40 offline). These results support treating returned bytes and identity separation as explicit evidence requirements, not inferring read length or authentic attribution from a successful call (E10, E13).
- Q03: the archived Linux C++ synthetic FILE dispatch harness reports 40 cases, repeated with undefined-behavior sanitizer (not 80 unique). A separate reported independent replay of the positive-loss contract passed 41/41, with four additional counterexamples; opposite-channel movement yields HOLD_CHANNEL_CONTRADICTION, retaining observed deltas while leaving causal attribution unknown. Neither establishes positive native FILE or RT loss, same-generation STOP, or independent custody (E11–E12).
- Q04: a reported native diagnostic observed one suspended child in a held Job and terminated/reaped it without resuming application code. This does not demonstrate descendant containment, compiler execution, write confinement or independent custody. Separate offline scope checks rejected numeric-type drift (137/137 independent rerun); a consistent synthetic transcript still remained HOLD (E13–E14).

The formal gate review and unified static cold review retain HOLD across lanes (E15–E16). Q01 has no qualified commissioned storage/receiver link; Q02 lacks authenticated same-attempt kernel evidence; Q03 FILE and RT need distinct native loss/terminal evidence; Q04 lacks verified operational authority and independent custody. A fresh review context does not establish organizational independence. No qualified repeat delta, product savings or formal W07 acceptance is established by these records.

## 6. Evaluation plan (not run)

Research questions:
- RQ1: Does the protocol detect false improvement claims under missing events, duplicates, incorrect source attribution, invalid reuse, and mismatched comparison?
- RQ2: Can an independent observer and reconciler preserve known totals and abstain correctly with incomplete evidence?
- RQ3: What are its false positive/negative rates, coverage, latency, CPU/memory/storage overhead and failure modes relative to baselines?
- RQ4: Does the protocol generalize beyond the controlled Windows harness and across tokenizers, workloads and models?

Candidate baselines: candidate self-report; provider usage where available; independently tokenized full requests with aggregate counts; an instrumented OpenTelemetry-style collector; appropriate prior-art attribution baseline (especially TCA, subject to reproduction feasibility). Compare same task, scope, quality, model/tokenizer and boundaries. A ground-truth fixture generator must be independent of the evaluated collector. Real workloads need pre-registered paired tasks, quality rubric and repetitions. Report uncertainty and failed cases; use paired differences and appropriate confidence intervals. Freeze primary metrics before runs. Do not execute product experiments without existing owner authorization. The paper does not revise engineering contracts.

## 7. Limitations

Native FileIO correlation, full target send path, loss visibility and independent operational custody remain open. Synthetic WordPiece counts do not establish provider billing or full real-model tokenization. A trace's hash alone does not prove observation completeness or authorization. Windows-specific feasibility may limit portability. Related-work search is preliminary and novelty unverified. No measured 40%/60% product savings claim; those are existing PRD targets, not outcomes.

## 8. Discussion and conclusion (provisional)

Reliable efficiency claims require a clearly stated measurement boundary, independently supported attribution, and explicit abstention where evidence is insufficient. Whether the proposed combination adds research value beyond prior systems remains an empirical question. A paper-ready result requires full evidence audit, comparative evaluation, reproducibility and independent scholarly review.

## 9. Authorship, ethics and reproducibility

Owner to confirm author identity, contribution statement, affiliation, AI use disclosure, data licensing and target venue policy. AI-assisted research/writing is not an automatic authorship claim. Preserve exact source references and negative results; no private data, credentials, or unpublished sensitive payloads in public artifacts. No submission, DOI registration, patent claim or peer-review claim is authorized by this archive.

## References (initial, links in RELATED_WORK.md)

[1] LLMLingua (2023). [2] LongLLMLingua (2023/2024). [3] LLMLingua-2 (2024). [4] Total Cost of Agency (2026 preprint). [5] KVCOMM (2025). [6] CacheGen (2024). [7] OpenTelemetry GenAI semantic conventions. [8] Microsoft Event Tracing for Windows documentation. [9] CapChain (2026).
