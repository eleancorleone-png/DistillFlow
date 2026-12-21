# VS Code transport metadata and exact custody framing

- Engineering fix: `f717076b8d6777a30704a7ad8946c80189a60b23`
- Regression: [Actions 50880320850](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50880320850), Windows 2022 job 157049927343 and Ubuntu 24.04 job 157049927228 both successful.
- Historical combined occurrence: [50710993767](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50710993767), unchanged UNKNOWN. Its private raw frames were not exported. The compatibility mismatch is reproducible but no claim is made about that run's exact first rejection or terminal state.

## Verified change

The [pinned VS Code source](https://github.com/microsoft/vscode/blob/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/src/vs/workbench/contrib/mcp/common/mcpServer.ts#L1338-L1367) constructs request `_meta` explicitly; a progress callback may add a UUID token. The earlier custody decoder admitted only `name` and optional `arguments` and rejected both concrete forms. The fixed decoder admits absent or empty metadata and the one UUID-shaped progress token. It stores the input bytes untouched, does not treat metadata as a grant or binding, and does not expand the scope of the tool. Unknown keys, task dispatch, extra arguments, changed draft/project/occurrence/version and nonclean terminal remain refusal cases.

Local before/after: the two representative host forms failed on old code; 16 custody tests passed after the fix. Hosted jobs validate the synthetic codec and owned-child exit distinctions, not a new real editor interaction, S3, external custody or formal acceptance.

## Continuation

Use a new authorized synthetic occurrence only, with independently pinned updated witness leaves. Report fixed stage names for post-exit seal/reopen refusals without logging request or reply content. Require natural exit, guarded reopen, one exact version read, distinct-binding refusal, and cleanup. Do not replay or reclassify 50710993767.
