# W07 Q01 — personal receive-only transport R1 review

Disposition: **bounded offline components only; integrated/native HOLD**. The protected sender, receiver and one-shot state are distinct component candidates. None is an independently authorized Windows launcher.

| Component | Bounded evidence | Frozen source SHA-256 |
| --- | --- | --- |
| Sender | 16 author and 16 independent in-memory tests | `5dd1ddc5a0ea582b5f840568279e880669cc4de0a26140d96c44e0727dbecef4` |
| Receiver | 12 author and 12 independent in-memory tests | `971f176b7f038777f6d42a4209102c485f1f655ad85b72c9f5763390a2aa3851` |
| One-shot SQLite state | 10 independent in-memory checks; separate author-only real file reopen test passed | `1eb2278d6ae0f68b7227c60b90842b4d04a8a4c3379a7cafd189acc12a82a89d` |
| Joint harness | 9 author in-memory cases with explicitly mocked trusted boundaries; independent reviewer separately reproduced raw-frame agreement and deadline mismatch | `bc70b66e56252d37dc00e31074082f6b5056e5524d955bc90331c68fe953d434` |

The fixed 410-byte synthetic frame carried the unchanged 232-byte request body. The ACK fixture was emitted after clean end-of-input and after the protected commit abstraction. Independent review reproduced an actual *fixture* conflict: the sender reached its strict deadline before the receiver/store's later bind-relative cutoff, allowing the receiver to act too late. The joint fixture clamps the earlier cutoff; the production contract must pin one independently witnessed absolute same-clock deadline. State/receiver also require a joined receipt that retains the original frame evidence, ordered EOF, consumed state, and independently observed send event. Only externally held resources may be used for cleanup after a failed admission.

A separate R2 delta will address those interfaces; R1 is preserved. These tests did not open a socket, start a model, exercise the original Windows host, or establish OS custody or anti-rollback. Neither personal runtime nor formal acceptance passed.
