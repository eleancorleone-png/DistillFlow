# MITA R1 cold review handoff

Baseline: 44d42bdb4715061fc2e6781b1be38fd371aca6a0, with a separate MITA research branch. Review the published subset against original contract rows in `original-contract-matrix.json`. The revised scope is `offline-scope.json`. Existing TR materials are pinned and reused as evidence in `differential-oracle.json`, not treated as current execution. Reject any proposal whose necessary assertion or authorization is unknown; none of the seven formal candidates qualified. Do not infer role counts, signing algorithms, or formal eligibility from the incomplete expanded contract.

## Reproduce from this directory
Only run the exact archived, hash-checked offline files. With current Node and no package install, run:

```sh
node - <<'MITA'
const fs=require("node:fs");
const get=n=>fs.readFileSync("model/"+n,"utf8");
const model=get("mita-e0-evaluator-r1.js");
const harness=get("mita-e0-replay-r1.js");
const p=new Function(model+"\n"+harness+"\nreturn {evaluate,replay,sha256Ascii};")();
const result=p.replay(JSON.parse(get("mita-e0-fixtures-r1.json")),p.evaluate,p.sha256Ascii);
process.stdout.write(result);
if(result!==get("mita-e0-stdout-r1.json")) process.exitCode=1;
MITA
```

The expected output is byte-identical, 10 cases and 70 assertions. Inspect FR1/FR2 for hidden information leakage, FR3/FR4 for single-field differentiation under explicit model assumptions, and REC outcomes for no new effect. Reconcile-only remains distinct from execution, and an unknown original outcome must not cause replay. The local SHA implementation in the harness is fixture-only; it does not supply production authority or security.

The bounded evidence can be cold-reviewed now; a formal acceptance review cannot. No real authority, production keys, credentials, privileged routes, native run, or truly independent environment was used here. Leave `independent_review_completed` false until a distinct authorized reviewer returns a real result. Stop this round here; keep W07 paused.
