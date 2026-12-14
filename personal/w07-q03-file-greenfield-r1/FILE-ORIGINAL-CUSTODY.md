# FILE local read-to-custody correlation

`file_original_custody.py` joins the existing one-shot effect to the BR003
custody record. It does not launch a process, grant access or read the original.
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
   `flush_committed_once` exactly once. Before BR003 reserves an intent,
   `receipt_binding` checks the supplied payload against the committed read
   and requires the same authenticated capture/role context and STOP/header.
   These inputs are mandatory; using only a digest and matching artifact can
   spend the attempt on unrelated bytes. A rejected preparation closes the
   transfer without dispatch. After dispatch, only the owned writer closes
   it. Do not retry a failed or uncertain call. The receipt and original
   must be distinct; keep all three independently signed statements.
4. After a lost acknowledgement, `reconcile_local` takes only independently
   pinned inputs, preserved statements and existing stores. It compares all
   three detached signatures with E2's canonical bodies and the BR004 proof
   with the exact matched BR003 row. A mismatch or uncertain result stays
   unresolved. Neither role is asked to reissue the original operation.

This is correlation of two local observations, **not** atomic commit across
stores, current authorization, evidence of independent control, full E2
stream verification, a slot release, a positive loss result or acceptance.
The local DB is not rollback proof; a row cannot demonstrate who issued it
or which underlying descriptor path was used. The approved installation
must control the effect owner and verify the external enrollment, clock,
frontier and provenance. No real signer or endpoint is provisioned.

From this directory, run:

```
python -B -E -s -S -m unittest -v test_file_original_custody
```

The integrated case passes a dedicated reader to a separate child, then uses
that exact read for the distinct receipt's write, close and readback. It
uses plain temporary files and SQLite; explicit test-only marks check
the statement interface but are not signatures. The extra Linux test
`python3 -B -E -s -S check_file_custody_ed25519.py` runs the same cases with
the archived libsodium deterministic test-key fixture. Neither path runs
ETW, uses an actual ETL, writes a production journal or opens native DLLs
from the project. Windows execution has not been claimed.
