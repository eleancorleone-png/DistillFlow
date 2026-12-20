# v3 Windows installed synthetic witness: HOLD, reporting defect confirmed

Owner approved one hosted installed synthetic attempt. Exact commit `02813795388238a1461403853dd2cbc6c5c7cf95`, [run/job](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50668313888/job/156346372398), attempt one only. Direct terminal output:
```
2026-12-20T19:16:02.4013790Z DF3_BUILD_OK
2026-12-20T19:16:58.2790711Z DF3_HOLD_ACCOUNT_CLEANUP
```
Job failure; no successful ordinary/SDK/cleanup marker. No retry occurred. Build-only artifacts had already independently matched. The trial does not reveal whether the installed handoff passed before the cleanup issue, which cleanup failed, or whether resources remained; GitHub's generic orphan cleanup line does not prove fixture account/profile/ACL readback. No Owner-PC or real data/model action.

The exact ordinary wrapper ends with a combined cleanup Boolean that throws before reporting the primary result; individually caught profile/user/ACL/fixture/child failures are not separately emitted. This is a deterministic *reporting* defect, not proof of the root cause on the hosted VM. A reporting-only candidate was staged locally, unchanged product pins and cleanup actions, introducing separate allowlisted primary and cleanup outcomes, explicit unknowns, and build-directory cleanup. Local synthetic reporter matrix (4 primary/cleanup combos, 5 build-directory cases, 6 checks) reported passing by Codex; not a hosted reenactment. One possible future action is a separately authorized diagnostic run only after exact patch review, preserving no automatic retry. Do not reinterpret this historical HOLD.
