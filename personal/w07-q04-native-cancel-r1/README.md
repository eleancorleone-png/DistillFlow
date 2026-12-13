# Q04 — native cancellation and original integration gates

- [Evidence](evidence.json) records the **one tested commit** and the scope of
  hosted Windows results. On that run, cancellation had a confirmed terminal
  result before control returned (`SPENT`); delayed pending at caller return
  was not observed. This was a disposable local fixed-data pipe, not authority.
- Current fixture source delays direct inspection of the OVERLAPPED member
  until confirmed terminal and reap. The defensive fixture edit is not a new
  Windows result. Do not repeat merely to chase timing coverage.
- The retained Linux replay package uses function doubles and no Win32 I/O.
  Its exact replay supports holder-state regression, not Windows kernel claims.
- [Production wiring checklist](carrier-integration-checklist.json) records
  what must be real before activation. No live K/W or nested transport provider
  was supplied, and no original-host operation was performed.
