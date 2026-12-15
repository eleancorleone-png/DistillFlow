# Codex S05 · fixed R24 Q04 source-only review

Codex CLI 0.174.0, ChatGPT login, ephemeral read-only. CLI reported gpt-6.3-astra and high requested/execution configuration; quota charge and backend tier not independently verified. Source baseline ded76d970e82a6ff8af6571ef9a2df34059cc29c. Nothing below establishes a fresh link or qualifies a role.

### 1. Remaining authentic bindings

R24 implements both registration lease acquisition and confirmation. Its own harness explicitly requires three project symbols to remain undefined in the component.

| Required binding | Authentic input required |
|---|---|
| `df_q04_broker_current_custody_r24` | Independently qualified broker providing live, signed custody assertions and the retained original |
| `df_q04_release_policy_r24` | Independently approved custody public key, release digest, wire-contract digest and maximum age |
| `df_nc05_qualified_registrar_ed25519_root_r1` | Immutable, purpose-specific, independently approved registrar public root |

Evidence under `.handoff/model-tools/q04-custody-r24/` — `run.py:70–86`, `custody_r24.h:5–27`, `custody_r24.c:17–26,93–131`.

The isolated test supplies **all three** using fixture definitions and seeded signing keys (`test_custody_r24.c:1–30`). Its harness explicitly reports synthetic-only status (`run.py:92–95`).

**The wider role closure also matters.** Against the reviewed frozen R15/R16 composition, substituting R24 for the two custody ports leaves the following additional requirements:

- **Executor:** `df_nc05_trusted_borrow_controller_enrollment_byte_r2` and `df_nc05_trusted_confirm_controller_enrollment_byte_r2`.
- **Controller:** `df_nc05_authority_read_lease_r16`, `df_nc05_protected_reject_slot_r1`, `df_nc05_protected_nc05_only_at_use_r1`, `df_nc05_protected_retire_controller_r1`, `df_nc05_protected_server_snapshot_r1`, and `df_nc05_protected_server_retire_r1`.

Evidence under `.handoff/model-tools/q04-controller-r15/` — `run.py:16–23,131–159`, `closure_r16.py:121–132,152–156`.

That is **five executor and six controller binding requirements** for this composition, counting the registrar root once. This is a source-derived inventory, not a fresh linker result.

### 2. Authority software cannot self-issue

The builder cannot legitimately manufacture independent registrar qualification, actual local enrollment, protected-original provenance, live custody, observer prearming, effective rights, current revocation status, or durable one-use admission.

The relevant contracts explicitly reserve these facts to independent owners:

- `q04-nc05-native-registration-provider-r1/nc05_trusted_registration_read_lease_r1.h:17–33`
- `q04-nc05-ipc-byte-read-r2/nc05_controller_enrollment_byte_r2.h:5–23`
- `q04-controller-r15/protected_r16.h:5–28`
- `q04-controller-r15/observer_r16.h:5–12`

All four paths are relative to `.handoff/model-tools/`.

Fresh keys, matching hashes, successful signature verification and local handle observations cannot independently establish those facts.

### 3. Legitimate reuse

**Yes.** Existing primitives are reusable within their documented scope.

- **Registrar verification** — CNG SHA-256 over the complete 480-byte original and libsodium Ed25519 verification over its 416-byte signed body. Success remains candidate-only. `q04-registrar-cursor-r21/nc05_held_registration_review_r2_c5287_cursor_r21.c:107–155`.
- **Custody verification** — canonical 512-byte assertions, fresh challenges, phase separation, distinct public keys, bounded timing and lease continuity. `q04-custody-r24/custody_r24.c:17–26,31–60,93–131`.
- **Runtime initialization** — the frozen executor already initializes sodium before registration verification. `.handoff/checkpoints/W07-Q04-R1-NATIVE-ENTRY-AND-ABI-20261214/executor_entry_r2.c:189–212`.

The prospective registration format also explicitly excludes resolution of historical signing authority (`q04-nc05-held-registration-review-r1/nc05_held_registration_review_r1.h:6–9`).

### 4. Two checks for the new release builder

1. **Enforce separate role-specific linkage and provenance.** Require exactly one approved owner per required symbol, reject synthetic/test objects and defines, verify the complete dependency closure, and preserve distinct executor/controller attempt providers. Extend `q04-controller-r15/closure_r16.py:24–67` to cover the R24 symbols and their actual owners.

2. **Require independently approved binding evidence before release acceptance.** Verify the provenance of both public roots, release/wire policy, broker and protected providers against the exact resulting images. Keep missing or unqualified evidence at HOLD regardless of successful compilation or cryptographic tests.

**Audit boundary:** Source inspection only. No builds, execution, protected-resource access, network access or modifications. No new release or acceptance is claimed.
