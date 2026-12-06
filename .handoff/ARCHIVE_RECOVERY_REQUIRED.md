# Archive recovery — exact remaining owner retrievals

This file lists only items that the current connected Library/Chat history retrieval could not make available. No item below is being represented as archived.

## 1. One file to download and attach

- ChatGPT Library → **DistillFlow** folder
- Exact path: `/DistillFlow/DF6_W05_R1_001_Review_Package.zip`
- Size: 2,389,885 bytes; created 2026-12-05
- Why needed: the file exists, but the connector reports that this Project file has no authorized raw-byte materialization path. Neither text materialization nor ZIP text reading is available. Download the original ZIP from the Library UI and attach it to the current chat. Do not recreate or repackage it.

The already archived W05 independent rereview receipt is `DF6_W05_R1_001_Independent_Rereview_Receipt.extracted.json`. It binds the review to candidate commit `12780ade69c35728a7419067c01987a3270175ee`, but does not replace the source package.

## 2. Chat-only W07 outputs — no standalone ZIP was created

- Conversation **生成R3修订**: search `minimal_R3_to_R4_patch`, `revision: 4`, and `DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-001`; retrieve the complete R4 patch body.
- Search Chat History for `DF6-W07-MEASUREMENT-DESIGN-REMEDIATION-IR-003` and `IR004` / `approved_IR004_verdict`; retrieve the complete review outputs/receipts.
- Conversation **Review Evidence Retrieval**: search `DF6-W07-MEASUREMENT-DESIGN-INTEGRATION-001` and `bounded_final_integration_verification`; retrieve the complete integration result and Owner approval.
- Conversation **New chat** dated 2026-12-06 around 22:07 (+08:00): search `DF6-W07-RUNTIME-QUALIFICATION-001`; retrieve the complete original JSON, especially the full `residual_material_blockers` object.

The R4 patch, IR-003/IR-004 outputs, integration result and runtime JSON are described as chat-only in the retrieved history; no exact standalone filenames or attachments were evidenced. Do not search for invented ZIP names.

## 3. WPR/ETW boundary

- Existing WPR profile/provider inventory is available as `/粘贴的文本 (1)(5).txt`; a redacted capability-only extract is archived separately.
- Kernel Network/File event schemas are recorded as a conversation extract from **执行审计查询**.
- No actual `.etl`/WPR trace filename, event log, or saved capture output was found in the retrieved records. Provider inventory and event schemas are not actual event records. Do not treat them as Q02/Q03 proof.
- A separate `DF6-W07-CAPABILITY-BINDING-001` file is not required; the Owner explicitly rejected that as a prerequisite.
