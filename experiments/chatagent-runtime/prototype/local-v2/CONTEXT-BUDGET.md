# Single-chat budget and checkpoint: integrated offline evidence

Historical baseline: `370ceb8bfb3eb2b1d8e6934833ed8fe2c1867060`. The checksums and status in this note describe that version only; see [TOOL-GUIDE.md](TOOL-GUIDE.md) for the later guard.

Base core and mock adapter pinned at c8edbda1b4946a4d7de45a1723b211ff65c98f37. This delta adds a bounded wrapper; no modification to the three mock tools or the live private Site. Run `python -B -m unittest -v` in this directory.

Cloud Linux author run: 36/36 passed (24 existing + 12 new). Cases include finishing with one start; refusal before dispatch at the call/byte cap; early checkpoint; reserved checkout space; withholding unexpected over-limit output; conservative hold on unknown effect/response; no second claim of the same attempt after a new session; verification of owner context; explicit stop on new confirmation. Defaults are synthetic fixture values, not platform context-window estimates. User-visible transfers are bounded when they pass through the wrapper; this does not meter host messages, hidden context or provider tokens. Checkpoint carries the task, source digest, validated progress and receipt reference, not secrets. New sessions do not automatically resume incomplete mutable steps, and a commit of unknown outcome requires read-only reconciliation. Model may ask for an earlier checkpoint, not change limits or auto-open a chat.

Scope remains author-tested offline prototype. This new delta has not been independently reviewed or deployed. The hosted Android/web evidence was for the earlier synthetic plugin, not this wrapper. No automated dispatch, real project integration, subscription API call, or new Work/Codex task. Next checkpoint: independently review the guard, then wire a separately permissioned private synthetic adapter without replacing the current pilot.

SHA-256: car_chat_budget.py 1e6cf6311f67fc44eda1726daa5ebd62c09a8f4dddbae75a3a38815ae67a7bee; test_car_chat_budget.py e5172c12c0e01db669be001d403444513d2f59eb1fc25f8efa4e5123da23d8c6.
