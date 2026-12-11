# W07 Q01 — receiver R2.1 and Windows witness R2 cold reviews

**Bounded offline fixes passed. Native execution and personal/formal acceptance remain HOLD.**

Receiver R2.1 now requires both TCP establishment and independently supplied identity binding to occur strictly before a common connect deadline. The independent reviewer reproduced the R2 error at the deadline and one nanosecond later, then confirmed zero reads, ACK or cleanup under R2.1 for both. One nanosecond before the deadline remains a positive control. R2.1 ran 17/17. Exact frozen receiver source SHA-256: `af726392f2c690ee51fe10a2bbdfe7b04a049fe7c2f74b64fe2dc3704681ea04`.

The separate Windows IPv4 witness R2 re-ran 20/20 synthetic ABI checks. Public status is a fixed taxonomy; a caller-provided error cannot inject arbitrary text or promote a chosen status. An internally trusted cleanup callback is not explicitly handed exception details, but code in the same Python process may still inspect ambient exception state. Frozen witness source SHA-256: `3241d924171cca0175cf3d787c290233fa8fce021e8bf574cfcd9b426e4db8bc`.

An OS TCP table is only bounded evidence of tuples and context-binding PIDs, not proof of the current socket holder, unique socket object, network compartment, or continuous custody. The bridge still requires actual independently held process/connection lifetimes, at-effect permission/deadline enforcement and protected exact ACK observation. No Windows APIs, real sockets, model runtime, protected setup, or native acceptance were exercised by these reviews.
