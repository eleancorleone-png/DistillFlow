# Q04 O1a first native negative attempt — loader HOLD
- Owner approved O1a build plus at most one no-service native invocation.
- Source commit 96caba60a103b4e499005f1d16dfc0cbb2b4bf39, blob a597f5398d688aa3f3ddc50a15618c216f747e95, SHA256 4db8fd6b58c1e33fc214fb32b454a5f3a51db7700b1ef7ebdf4c451a01b5b5df.
- Native MSVC compile and Microsoft link both returned 0. Observer EXE 138240 B, SHA256 fc02cd40ed4aa03ef25bfddd7dd66dfb6580f8e965111f43b1445a033c08fab6, static imports ADVAPI32 and KERNEL32.
- Pre-start: service absent (SCM 1060), final path AppLocker AllowedByDefault, no user-mode enforced code-integrity claim carried beyond this host reading. One Windows process-start attempt threw a Side-by-Side startup exception. Observer entrypoint did not run, no app-level HOLD recorded. Do not count the negative test as passed.
- Read-only follow-up: Application SideBySide Event ID 59 points to invalid XML at embedded manifest line 5. SCM still 1060 and observer process count zero.
- Read-only embedded XML comparison, 3/3 artifacts inspected: O1a, F1 and C1a all contain malformed unquoted attributes in the same requestedExecutionLevel fragment; all three failed XML parsing. All remain unpublished for use. F1 already separately HOLD for independent Job observation.
- Candidate correction, not_run: preserve originals, reuse pinned object files, remove custom MANIFESTUAC argument and use documented MSVC linker default asInvoker plus embedded manifest. Add deterministic static XML validation before any launch. Do not start or register a service. Corrected link/launch not yet authorized; no automatic retry. Source changes not required to address this packaging defect.
- Microsoft documentation: https://learn.microsoft.com/en-us/windows/win32/sbscs/application-manifests
- Deterministic program tasks: 3 (build/invocation; event/service readback; three-artifact XML diagnostic). Agents: 0. No policy changes or custody evidence writes; no formal or personal acceptance.
