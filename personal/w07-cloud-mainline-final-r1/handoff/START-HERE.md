# W07 private handoff entry and launch boundaries

The privately delivered `W07-Original-Host-Handoff-R2.zip` is the actual
workpack. Verify its separately communicated SHA-256 first; extract to a
fresh private directory and run `py -3 -IB Verify-Workpack.py` at its root.
The verifier reads bundle files only. It does not probe or authorize a host.

[Read the activation and remaining evidence boundaries](../evidence.json)
before planning a separately authorized original-host read-only preflight.
Do not start a candidate, change permissions, start ETW or repeat an unknown
effect based on the presence of a file or a hosted fixture outcome.
