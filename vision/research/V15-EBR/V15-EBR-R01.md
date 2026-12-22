# V15-EBR-R01 — Engineering problem formalization
2026-12-22. Owner requested research directly with Chat. Candidate synthesis of AIF/FGAO/UGCD/PCS/CNIA/ACPN/IDR/SBEA/CLCM and AMCIA; no product implementation or V1 scope change. Sources: STRATEGY-ATLAS-R5, inspiration vault 031–048 and AMCIA entry, AMCIA S01/S02, E15/E18/E20-CAL-R2, DF-V15-ACCESS-PROBE-001. E22 locked, formal reveal unresolved; not treated as independently proven.
Problem P=(G,S,A,H,E,B): goal,state,actions,hard constraints,evidence,budget. Feasible route set Omega(S) consists of admissible sequences reaching G. Distinguish execution, observation, transformation and exploration. Proposition: deterministic repeated observation of unchanged relevant state with complete retained result and no new observation channel adds no information about that state; does not exclude stochastic/transient failures or changed environment. Observation result is not a universal proof of impossibility.
Actual Python exhaustive pilot: three alternative routes, each two disjoint binary prerequisites; all 64 assignments equally counted. Full checks 384, short-circuit checks 222, mismatches 0, reduction 42.1875%. Equal abstract check costs, supplied route structure, known binary facts, no UNKNOWN, no execution side effects. Decision is existence of a viable route only, not all routes or full diagnosis; baseline deliberately exhaustive, not strong optimized scheduler. No actual Dot improvement claim.
Reproduce:
```python
import itertools
a=b=bad=0
for x in itertools.product([0,1],repeat=6):
 y=any(x[i] and x[i+1] for i in (0,2,4)); c=0; z=False
 for i in (0,2,4):
  c+=1
  if x[i]:
   c+=1
   if x[i+1]: z=True;break
 a+=6;b+=c;bad+=y!=z
print(dict(cases=64,full=a,adaptive=b,mismatches=bad))
```
Candidate asset: goal-bound route predicates, evidence provenance, relevant-state fingerprint, invalidation conditions, alternative routes, fallback UNKNOWN, cost ledger. Reuse observation only if scope, version, freshness and dependencies match. Never omit mandatory independent acceptance or authorization checks. Next R02: ternary evidence, shared dependencies, state changes, competing route costs and stronger baseline; then historical replay with held-out cases. No extra paid API, no original PC, no CAR calls, no independent review. Research only.
