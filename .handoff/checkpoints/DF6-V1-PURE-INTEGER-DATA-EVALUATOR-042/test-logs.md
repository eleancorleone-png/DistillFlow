# Hosted checks

[Final Windows/Linux run](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50094865880), Python 3.11.9: both hosts 11 focused checks and 6 legacy worker checks passed; Windows 16 legacy transaction checks passed; Linux 2 passed with 14 platform skips. No installation or new transaction integration.

Five exact observations: scale(4) matched 10; scale(5) actual 13 / expected 12; floor_shift(7,3) matched -3; floor_shift(8,3) actual -3 / expected -2; floor_shift(1,0) rejected division_by_zero with no value.

[First red run](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50094051356): test omitted Name.ctx depth and witness rejected dynamic getattr; corrected test and direct AST attribute access. [Second red run](https://github.com/eleancorleone-png/DistillFlow/actions/runs/50094570112): Windows 3.12.10 failed native legacy inode/device assertions despite passing new component tests; Linux passed. Final matrix pins the existing candidate's Python 3.11.9. No fix or compatibility claim for 3.12.10.
