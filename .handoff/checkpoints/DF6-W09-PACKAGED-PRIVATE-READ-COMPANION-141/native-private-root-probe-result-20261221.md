# Native empty private root reservation probe PASS

The Owner approved the hosted directory-only probe, a trigger-only change, and if necessary one standard Git submission using the existing local Git identity. The GitHub connector initially showed no Actions entry, but a later readback found the already completed run for the connector's trigger-only commit `01275ca3d8a37a7c04972036f9ad9a9d9b63ba96`. Codex stopped read-only when it found the completed run; the staged subsequent push was not made and did not trigger an additional run.

Exact [hosted Windows job 156368400088](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50675315542/job/156368400088) succeeded once. Actual output:
```
2026-12-20T20:22:20.8805740Z DF3_ROOT_PROBE PHASE=RESERVATION REASON=NONE WIN32=NONE TEXT=SDDL_DIFF
2026-12-20T20:22:20.8806897Z DF3_ROOT_PROBE_CLEANUP=PASS WORKSPACE=PASS
2026-12-20T20:22:20.8807566Z DF3_ROOT_PROBE_NATIVE_RESERVATION_ONLY_PASS
```
The two empty native-created temporary directories passed protected DACL, allowed owner and exact semantic ACE checks. The read-back SDDL string did not match the raw template; text difference alone is not a permissions mismatch in this observed probe. Both directories were removed nonrecursively and absence read back; workspace snapshot remained exact. The run had no checkout, package install, disposable user, product, SDK, or VS Code. It does not prove access denied for an actual ordinary identity, installed handoff, real model, or formal acceptance.

Next candidate would integrate the exact semantic owner/protected-DACL/two explicit allowed ACE checks in the private-root witness and retain effective ordinary-account denial and full cleanup evidence, not broadly weaken ACL comparisons or reinterpret prior failures. No automatic new run.
