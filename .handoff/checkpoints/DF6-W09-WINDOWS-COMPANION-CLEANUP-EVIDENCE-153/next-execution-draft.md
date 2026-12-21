# Draft: safe next action when offline verification fails

Extend the actual installer CLI with one safe fixed recovery label on failure. Reuse existing archive, workspace, receipt, tree and object reasons. Preserve exit status and diagnostics boundary. Prove correct install and failure via the same source-isolated CLI with no path exposure; product doctor is not an independent verifier.
