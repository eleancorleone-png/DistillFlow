# FILE local read-to-custody correlation

`file_original_custody.py` joins the existing one-shot effect to the BR003
custody record. It does not launch a process or grant access. Only the
separate E2 committer consumes an independently admitted original stream.
Only run it inside an already admitted installation with pinned module roots.
Its test stages the existing BR003/004, same-run and E2 Python modules using
the repository layout; this is not a production import or trust policy.

1. Bind the admitted E2 capture scope, enrolled role pins and raw STOP/header
   using `original_context` as the A1 OriginalReadPin context. The controller
   still has to authenticate the pre-STOP pin, lease and returned snapshots.
2. Once the effect owner has committed the exact read, `committed_receipt`
   obtains deterministic receipt bytes from a read-only join of the authority
   epoch/head, grant, intent, consumed follow-up and committed digest.
   An unconfirmed attempt has no fallback or implied retry. The ordinal floor
   is an independently supplied lower bound on the current head, not an
   assertion of the original read's exact ordinal.
3. Pass the existing exclusive receipt writer from `WriterHandoffPort` to
   `close_for_attestation_once` exactly once. It calls `flush_committed_once`
   internally, then gives the actual returned close handoff directly to E2
   `writer_close_statement`. It returns the binding and **unsigned** close
   body to the writer role. Do not call both entries on one transfer.
   Before BR003 reserves an intent,
   `receipt_binding` checks the supplied payload against the committed read
   and requires the same authenticated capture/role context and STOP/header.
   These inputs are mandatory; using only a digest and matching artifact can
   spend the attempt on unrelated bytes. A rejected preparation closes the
   transfer without dispatch. After dispatch, only the owned writer closes
   it. Do not retry a failed or uncertain call. The receipt and original
   must be distinct; keep all three independently signed statements.
4. A separately authorized isolated committer may call `assemble_held_once`
   with the independently pinned role/STOP/header context, the returned
   receipt and all three detached signatures. It first joins both stores
   to the exact BR004 proof. The pinned `CustodyAssembler` checks all three
   statements before streaming the original to exact EOF and checking its
   digest. Volume, full FileId, size and position are checked around this
   operation. The output is E2's bundle digest only after successful close.
   This is **not** a terminal settlement or proof of positive loss.
5. After a lost acknowledgement, `reconcile_local` takes only independently
   pinned inputs, preserved statements and existing stores. It compares all
   three detached signatures with E2's canonical bodies and the BR004 proof
   with the exact matched BR003 row. A mismatch or uncertain result stays
   unresolved. Neither role is asked to reissue the original operation.

Transfer only a dedicated, unbuffered, zero-cursor `io.FileIO` opened in
binary read-only mode with `closefd=True`. The committer takes ownership of
a valid open transfer even on later refusal. Other wrappers and borrowed
descriptors are not accepted or closed. Never pass the effect owner's reader
or the pre-STOP anchor. A Python read-only mode is **not** proof of Windows
access rights. The holder must independently admit and protect this distinct
operation, OS rights, object stability and current authority throughout.
Without that authorization, do not supply a stream. Never reopen by path,
rewind, retry the operation, or convert a local row into a grant.

Local correlation is **not** atomic commit across stores, independent
control, full stream verification, a slot release, or acceptance. The
isolated assembly path adds stream verification, not those other claims.
The local DB is not rollback proof; a row cannot demonstrate who issued it
or which underlying descriptor path was used. The approved installation
must control the effect owner and verify the external enrollment, clock,
frontier and provenance. No real signer or endpoint is provisioned.

From this directory, run:

```
python -B -E -s -S -m unittest -v test_file_original_custody
```

The integrated case holds a second ordinary read stream across delivery of
a dedicated reader to a child, then uses the committed read for a distinct
receipt write, close and readback. The test substitutes the assembler's
protected loader only, exercising the existing E2 assembly and streaming
implementation with synthetic inputs. Linux substitutes device/inode for
Windows identity. It uses temporary files and SQLite; test-only marks check
the statement interface but are not signatures. The extra Linux test
`python3 -B -E -s -S check_file_custody_ed25519.py` runs the same cases with
the archived libsodium deterministic test-key fixture. Neither path runs
ETW, uses an actual ETL, writes a production journal or opens native DLLs
from the project. Windows execution has not been claimed.
