# Q04 Program-first / Agent-on-demand — P1 execution receipt

Baseline: native-build-only commit 1de21831d01b8f89a079e98c360ffc523e1a0b1a.
The fixed read-only PowerShell entry is pinned in d82866a47d1f40ea4bac931b7194de4e8e313514; that copy was read back and compared byte-for-byte against the original-host input. Program first for fixed checks; use a high-capability agent only for unresolved security logic, complex diagnosis, or independent review. A passed read-only test never enables a native run. HOLD on uncertainty, no automatic retry; new authorized effects are separate.

```json
{
  "schema": "q04.native_preflight.v1",
  "checks": [
    {
      "id": "f1_digest",
      "ok": true,
      "failure": null
    },
    {
      "id": "c1a_digest",
      "ok": true,
      "failure": null
    },
    {
      "id": "f1_build_acl",
      "ok": true,
      "failure": null
    },
    {
      "id": "c1a_build_acl",
      "ok": true,
      "failure": null
    },
    {
      "id": "literal_paths_nonreparse",
      "ok": true,
      "failure": null
    },
    {
      "id": "both_lab_users_disabled",
      "ok": true,
      "failure": null
    },
    {
      "id": "secondary_logon_running",
      "ok": true,
      "failure": null
    },
    {
      "id": "service_name_sid_matches",
      "ok": true,
      "failure": null
    },
    {
      "id": "service_name_unregistered",
      "ok": true,
      "failure": null
    },
    {
      "id": "intended_publication_paths_absent",
      "ok": true,
      "failure": null
    },
    {
      "id": "umci_not_enforcing",
      "ok": true,
      "failure": null
    }
  ],
  "executed_checks": 11,
  "passed": 11,
  "observer": "not_qualified",
  "final_path_policy": "not_evaluated",
  "native_run": false,
  "service_registration": false,
  "write_authorized": false,
  "gate": "HOLD"
}
```

One original-host program batch; 11/11 enumerated preflight checks. This is coverage of the enumerated preflight suite only, not whole-product coverage. Neither final published-path policy, independent live observer, actual token and process-handle binding, or cleanup has been observed. No service was registered, no product runnable was launched, no keys or evidence written, no host-wide policy changed. The fixed script has no publishing, dispatch, or deployment entry.
