# E03-R2 independent evidence replay

2026-12-19. Source: Owner-uploaded CAR_E03_R2 evidence collection, six embedded files. Actual local extraction and execution performed by independent Chat archival session.

| File | Bytes | SHA-256 (independently matched) |
|---|---:|---|
| car1.json | 19539 | 6c6cfbed46cfe24b9acde59a0f9b945abe97345eddc307c45902219122144107 |
| car2.json | 17775 | 43671da1c5c4d701e20a6c8f71446c4ee79a8ccce6f9e3be05d9efc396023991 |
| solve1.py | 1371 | bf54026487385a03e0ee3d3e3dd4726d690971b19e3475bda3cc435d75e3ff39 |
| solve2.py | 1249 | ea8ba10ab60b0a97dc901c36cb20f45ce37ced4b4ddef5bc4b52820761204e91 |
| crosscheck.js | 2440 | 5ce847b5f6f256750d5dab9635edf911935f859cea3882d8f7d4cbcc9e77c8ec |
| verify.py | 966 | f0e6d63f390ea9de379cbc3dbd9fba43c11f3bd5602931ac64d4c5dc690d87a2 |

Actual commands: python verify.py; node crosscheck.js; python solve1.py; python solve2.py. All exited successfully.

verify.py output:
```
1 流程 []
1 基准 []
1 双轨 []
1 认知 []
2 认知 []
2 双轨 []
2 基准 [(6, 2, 'D', 'DF')]
2 流程 [(6, 2, 'D', 'DF')]
```
crosscheck.js output: true / true.

Main reference:
```json
[["ABCDEFGHIJKL",17,1,[4,5,6,7,8,15],1,"READY",0],["BCDEFGHL",14,1,[1,2,5,8,11,15],0,"HOLD",1],["CEF",12,1,[5,6,7,8],2,"READY",0],["IJK",9,2,[2,4,11],0,"HOLD",3],["DEFGHIL",15,1,[2,5,8,11,14,15],15,"READY",0],["GH",8,1,[1,2,11],0,"HOLD",1],["ABCDEFGHL",19,2,[1,2,3,4,5,7],2,"READY",0],["EFGHL",null,0,[],0,"HOLD",null]]
```
Supplement reference:
```json
[["ABCDEF","DF",5,1,"24",1,"READY",0],["CD","D",4,1,"26",0,"HOLD",1],["BDEF","D",5,2,"06",0,"HOLD",1],["CEF","CF",2,1,"2",8,"READY",0],["ABCDEF","BDF",5,1,"235",4,"READY",0],["DEF","DF",null,0,"",0,"HOLD",null]]
```

All ten submission byte counts and hashes matched, both exported states REVEALED, score digest consistency and recorded score/lock/reveal timestamp ordering passed. 414/416 fields, 56/56 release decisions. Replay is of supplied controller programs, not independent historical execution audit. Lock record digest itself not recomputed; no live CAR read, server authentication, platform isolation or independent subjective regrading. Raw files retained in Owner upload; this GitHub addendum contains verification manifest and outputs, not raw file contents. Prior report commit db641c942f482eea9d29153d40ceaaac7b7a3725 remains intact. Owner-reported quota cost remains unverified account observation.
