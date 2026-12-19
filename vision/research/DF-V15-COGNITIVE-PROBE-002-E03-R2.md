# E03-R2 — research report archival record

Source: Owner-uploaded E03-R2.md, 2026-12-19. This is a report-level archive, not the raw evidence package. Experiment identifiers omitted from public record. Original report retained by Owner.

## Reported results
| Arm | Main score / correct fields | Supplement score / correct fields | Supplement exact rows | Seat order | Input characters | Original answer bytes |
|---|---|---|---|---|---|---|
| Baseline | 100 / 56 | 98.61 / 47 | 5/6 | b,c | 832,682 | 830,558 |
| Cognitive | 100 / 56 | 100 / 48 | 6/6 | d,a | 907,748 | 870,610 |
| Engineering | 100 / 56 | 98.61 / 47 | 5/6 | a,d | 893,742 | 822,585 |
| Combined | 100 / 56 | 100 / 48 | 6/6 | c,b | 968,808 | 847,601 |

Both rounds reportedly REVEALED. Main: eight fresh cases, four READY, three budget failures, one structurally infeasible; 16 tests, up to 65,536 subsets, edge deletion, cycles, double coverage, exclusion, dependency, tied optimum and redundant supersets. Local computation allowed. Supplement: six fresh log replay cases, three READY, two budget failures, one structurally infeasible; reasoning only for execution seats. Separately scored after main ceiling observed. All 56 release decisions correct; 414/416 objective fields correct. In supplement case 6 log 24D5F7, F invalidates old F coverage, only 7 restores one source, below two required. D not restored after change; disabling 0,4,6 leaves only 2 to cover D. Baseline and engineering omitted F from DF gap; cognitive and combined correct. Each loses 25/18 points. No causal or net productivity conclusion.

Design: same default model configuration reported, fresh native session per arm, history inheritance disabled, seat-specific credentials, fixed arm assignment, randomized anonymous aliases at publication. Input lengths unmatched. Six dimensions facts25, decision25, constraints20, evidence15, uncertainty10, efficiency5. Fixed repository R2 plan not obtained. One seat per condition per round. Task and tool conditions changed simultaneously.

Reported verification: JS bit enumeration and Python combination enumeration for main; event replay and last-event comparison for supplement; reference outputs agree. One fresh blind seat per round sees anonymous answers, common problem, rubric and reference. Controller sees named originals. Mapping empty at lock; alias scores checked after reveal. Ten submission UTF-8 sizes and SHA-256 reportedly verified. Lock digests main d022b15ba7769f682d744ad74caa6b71ca1472ecbf88db3da3da0c4c8dd8bc56; supplement d9a6bc870b9f2ec602f12787e2e873da0f4416c1e589ef7c93f2be95bb40700c. No proof of server identity, hardware isolation, external timestamps or all internal operations; shared environment with instructions not to use shared files.

## Cost
Work displayed 373 seconds. Management 300.46 seconds (Beijing 10:41:55.472–10:46:55.930), excludes initial discovery and report preparation. Creation-to-reveal 127.34 and 98.37 seconds. Approximate dispatch-to-last-submit 61.45 and 46.24 seconds. Ten subagents (8 execution, 2 blind); 34 CAR calls (per round create1 claim5 submit5 read3 publish1 lock1 reveal1). One management missing-parameter error, one cognitive seat parsing correction, no duplicate submission or safety block reported. Main seat self-reported seconds 19.9/28.75/30.44/30.9, calls 4/5/5/6; blind 12.3s,4 calls. Supplement execution claim+submit time 1.1/1.2/1.2/1.5s, not full inference; blind 18.3s,2 CAR calls. No human intervention, main Dot, paid API or purchased quota reported. Actual tokens and total tool calls unknown.

Owner separately reported a 17 percentage-point reduction in remaining five-hour quota during this run. This is an account observation, not independently verified telemetry or isolated attribution. Owner judged economics unacceptable. Do not infer a model-specific cost ratio or linear forecast. Suspend routine Work batch experiments pending lower-cost orchestration.

## Archival verification and limitations
Arithmetic checked from report: 4*56+47+48+47+48=414 of 416; 4*(8+6)=56 decisions; 100-25/18=98.6111. No independent raw answer, source replay, digest or CAR server verification in this archival session. Report references car1.json, car2.json, verify.py, crosscheck.js; none supplied in current upload. Full evidence archive remains pending. No claim of exact reproduction of original report: this is a public-safe structured transcription.

Recommendation: retain candidate cognitive card tracking validity/restoration by test and module. Future matched normal-tool conditions, multiple randomized batches, length-matched neutral control, omission and false-release metrics, cost per exact case. No evidence to mandate combined assets.
