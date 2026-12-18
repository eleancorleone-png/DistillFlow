# 064 · Retain an already verified result locally

In the installed, dedicated Windows `workspace --half --pinned-data` fixed synthetic verification flow, first complete the existing two approvals and view the VERIFIED result. Choose **本地留存这次结果** only if you want to keep it. A completed session does not otherwise create this result file. The action is available once; it uses the existing private directory and atomic no-replace writer to retain `task-result.json`. It verifies the current isolated evidence without rereading the selected original or repeating the tests.

After stopping the workspace, select the file and its independently retained SHA-256 with `task-result-review --file ABS --sha256 HEX`. This new record can be read only through that CLI, not the old 044 browser page. The installed reader verifies exact bytes and the fixed underlying case bindings. A matching hash does not establish who produced the file, make it a new approval, or authorize replay.

If the save response is lost, keep the evidence; do not repeat the action or assume the file was saved. A storage or delivery error does not change the earlier verification result. Linux runs the read-only checks; the Windows-specific writer was not added there.

This round is scoped to the existing fixed synthetic 043 path, not arbitrary project verification, W13 strategy updates, a release or formal qualification. The 041 and 053 local HOLDs remain. See [hosted checks](test-logs.md) and [independent evaluation](independent-review.md).
