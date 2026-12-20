# W09 desktop version-bound consent component

Scope: source-only work on candidate base 89c7d8d2ce2a03cf25cc7d99567d6a46cc37e532; no release or formal gate. Prior hosted synthetic pass 50676822668 is unchanged and was not repeated.

Product registration v2 checks the exact result binding before emitting the private challenge and rechecks the guarded snapshot before writing. The desktop adapter refuses legacy prompts, wrong binding, No/Cancel, expired Yes and repeated prompts. No/Cancel is the default; 45 seconds is the acceptance deadline, not a claim the native window automatically closes. Legacy v1 remains unchanged.

Local Debian Python 3.12: 21 focused tests OK. Full 771 tests: 605 passed, 163 skipped, 2 failures and 1 error. Unchanged base 760 tests: 594 passed, identical 163 skips and identical failing cases: test_second_consumption_rejected, test_owned_channels_and_phases, test_one_fresh_state_with_no_claim_permission_or_old_metadata. No native Windows dialog, editor launch, MCP initialization, tool discovery, model or Owner PC operation took place. No new incurred cost.

Independent static review accepted the bounded register-v2 component, not the desktop host. It identified the same missing trust entry: the adapter takes a frozen selection from a trusted local controller; no controller currently establishes that provenance or ties the session to the real VS Code client.

Next concrete step: reuse the installed guarded readback to obtain a selected exact binding in a trusted local controller, separate from VS Code configuration, prompt and stdout. Then build matching packages and verify genuine editor-managed MCP initialize and tools/list with no model or real project data, using a confined Windows test workspace and normal approval boundaries. Do not re-run the prior hosted witness or call this component an editor pass. Continue by workflow readiness, not a timer.
