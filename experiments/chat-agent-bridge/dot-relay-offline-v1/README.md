# DistillFlow ordinary Chat offline handoff utility

This tool is a transport aid for DF-EXP-CHAT-AGENT-BRIDGE-001, not a workflow executor. It does not read or send Chat messages, execute content, decide experiments, run retries, or alter the W07 controller. Policy and authorization stay with the owner. The archive includes synthetic fixtures only, and creates no live ledger. Python 3.9+ and SQLite from the standard library; tested on Dot cloud Linux. Commands print JSON receipts.

## Reproduce with synthetic data

```sh
python3 -B test_bridge.py
python3 -B replay.py
```

The replay exercises prepare, claim, a wrong-destination hold, a denied repeat claim, and clearing hold with exact synthetic observation. It sends nothing. Test receipts are delivered alongside the program. SHA256SUMS covers the shipped members other than itself.

## Bounded setup (only when explicitly approved for an exact route)

- The operator first identifies the approved one-shot route and freezes the exact policy file bytes. V1 is limited to this project and at most 32 one-shot routes in one ledger. Capture and observation must come independently from a supported connector/UI/Library, not the payload author. The operator pins policy SHA-256 and the randomly issued ledger ID outside the ledger; the CLI will not open a different identity by accident. Use one private folder/ledger for each approved immutable route set. Never reinitialize, copy, migrate, or restore a ledger as a way to retry. If the ledger is lost or rollback is suspected, stop. This local program cannot detect privileged tampering, offline rollback, or a cloned ledger.
- Policy JSON: `{"schema":"offline-chat-policy-v1","project":"DF-EXP-CHAT-AGENT-BRIDGE-001","routes":[...]}`. An entry uses `route_id`, `project`, `source:{chat_id,role,message_id}`, `destination:{chat_id,role}`, `mode`, `files`, and, for transcript modes, `offset_unit`. IDs must be exact lowercase UUIDs and roles must be separate chats from `coordinator`, `worker`, `reviewer`. Each original file is independently pinned in policy as `{library_file_id,name,size_bytes,sha256}`; order isn't evidence. Modes are `transcript` (no attachments), `files` (original opaque bytes only), `both` (all transcript-referenced attachments required). Offset units must be explicitly tested for the supported capture (`unicode_codepoint` or `utf16_codeunit`); don't guess.
- Stage exact connector structured JSON response bytes for each page. Do not parse/reserialize to “fix” redaction or reconstruct text from a snippet. Capture the exact assistant anchor with neighboring turns set to zero; offsets begin at zero, request cursors exactly chain, unchanged version and attachments across pages, no truncation/omission, and a terminal page with null next cursor. This strict profile may reject legitimate platform renderings; in that case use approved accessible original files or HOLD. Even accepted capture hashes certify captured bytes and complete rendered text under the connector's own pagination claims, not original Chat serialization or platform-signed authenticity.
- Intake JSON: `{schema:"offline-chat-intake-v1",source,destination,pages,files}`. `source` and `destination` equal the approved route bindings. `pages` entries are `{path,sha256,request_cursor}`, with first cursor null. `files` entries are `{path,sha256,library_file_id}`; file-only has empty pages, transcript-only has empty files. All artifact paths are basenames in the manifest's private directory. The fixture builder in `test_bridge.py` demonstrates these exact formats.

## Local sequence

Set `P` to the policy path, `H` to the approved SHA-256, `DB` to the private existing/planned ledger, `L` to the exact ID printed once by init, and `R` to the allowlisted route.

```sh
python3 -B bridge.py --policy "$P" --policy-sha256 "$H" --db "$DB" init
# Persist independently: the returned ledger_id. Do not rerun init for this ledger.
bridge() { python3 -B bridge.py --policy "$P" --policy-sha256 "$H" --db "$DB" --ledger-id "$L" "$@"; }
bridge prepare "$R" intake.json
bridge export "$R" offline-handoff.json
bridge claim "$R" offline-handoff.json
# Only the operator may now send once, only to the exact destination in the receipt.
# Copy exact_body verbatim and attach offline-handoff.json unchanged.
bridge verify "$R" observation.json
# If the send outcome is unclear:
bridge unknown "$R"
bridge status "$R"
```

The single winning claim verifies exported packet bytes, commits before returning the manual handoff, and emits the exact body and a claim-specific delivery tag so stale copies do not substitute. A committed claim with lost stdout is not reissued. An ambiguous or mismatched observation yields HOLD, never another send. HOLD can be reconciled by exact readback, without re-sending. If the claim receipt itself is lost, do not reconstruct it or retry; escalate to the owner. The operator, not this program, is responsible for never bypassing the claim and never sending twice.

Observation uses `{claim_id,destination,message_id,message_capture:{path,sha256},attachment:{path,sha256,library_file_id}}`. Capture the exact resulting **user** message using supported readback; independently download the single observed attachment by the Library identity in that capture, then hash those bytes. Destination Chat ID, message ID, exact body and delivery tag, attachment name/size/Library ID and exact attachment bytes all match or remain on HOLD. An attachment name, URL or digest claim alone is insufficient. The resulting VERIFIED state certifies local consistency of inputs, not independent platform attestation or that the recipient model read or obeyed the material.

Bounds: up to 16 transcript pages; 256,000 bytes per JSON input; eight original files of up to 512,000 bytes each; 1,500,000 bytes for the complete emitted packet; local regular files only. This is not a sandbox for recipients or proof against prompt injection: all content stays plainly marked untrusted, and the utility never interprets or executes it. No live connector compatibility, actual Chat delivery, autonomous dispatch/recovery, Windows execution or experiment acceptance is asserted.

### Known live connector incompatibility

A separate authorized read-only W02 witness observed three contiguous rendered spans at offsets 0–15,221, 15,221–29,155, and 29,155–38,820. Every page reported `content_omitted=true` and a non-null `previous_cursor`, including offset zero. First/middle pages reported `truncated=true` and a next cursor; the last reported `truncated=false` and null next cursor. Both candidate offset units happen to agree on that BMP-only sample, so it cannot identify the actual unit. Raw W02 capture therefore fails this utility's strict profile; do not discard flags, normalize them into a success, or use this output to claim complete original text. Use exact approved original files or HOLD. A future connector-specific profile would require separately validated semantics and independent completeness evidence.
