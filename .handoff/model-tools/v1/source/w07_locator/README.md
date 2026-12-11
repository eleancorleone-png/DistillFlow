# W07 Original Locator
Python 3.9+ only; no installation beyond Python. Run with an explicit stable local evidence folder:
```
python -I -B find_originals.py --root "<authorized directory>" --manifest w07-known.json
```
The supplied manifest pins three prior W07 package paths and checksums; use the known container directory as the root. For other evidence, list only the exact relative paths and expected hashes from an approved source. The tool does not search recursively or infer missing filenames. Run ordinary, without elevation, against trusted folders not being concurrently relocated or controlled by another user. It is not a security sandbox. Do not use network-mapped drives, credential stores, or private-key paths. It skips symbolic links and Windows reparse points and detects common concurrent file changes, but does not claim race-proof traversal.
Output is JSON on stdout; no files are copied, changed or extracted, and no network call is made. HASH_MATCH proves only matching bytes, not provenance, signatures or acceptance. A missing path means only that this path did not resolve. Exit 0 = all hashes match, 1 = one or more not confirmed, 2 = invalid input.
