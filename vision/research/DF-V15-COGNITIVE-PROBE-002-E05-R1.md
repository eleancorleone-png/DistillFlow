# E05-R1 — task intelligence demand reduction

Three single-sample arms: direct reasoning, formal event procedure, programmatic solving. All strict scores 90; semantic sensitivity 100, not a change to locked scores. The prompt did not specify nested idle array shape; all returned [4,9] instead of [[4,9]]. Ceiling effect, reused task and possible memory contamination, no measured inference tokens/time or independent tool-execution evidence for C. No evidence of reduced minimum intelligence demand. Controller ran deterministic JS oracle and independently compared all scored fields after reveal. Server digest consistency observed, not independently recomputed. No extra Dot or paid API in controller workflow. Public record omits live experiment ID and credentials.

## Executed oracle source
```js
const tasks={"A":[3,[]],"B":[2,[]],"C":[4,["A"]],"D":[1,["A","B"]],"E":[2,["C","D"]],"F":[1,["B"]]};
function solve(tasks){let t=0,done=new Set(),running={},timeline={};while(done.size<Object.keys(tasks).length){for(const w of Object.keys(running))if(running[w].end===t){done.add(running[w].id);delete running[w]}for(const w of [1,2]){if(running[w])continue;const id=Object.keys(tasks).sort().find(k=>!timeline[k]&&tasks[k][1].every(p=>done.has(p)));if(id){const end=t+tasks[id][0];timeline[id]=[w,t,end];running[w]={id,end}}}if(done.size<Object.keys(tasks).length)t=Math.min(...Object.values(running).map(x=>x.end))}let idle=[],prev=0;for(const [w,s,e] of Object.values(timeline).filter(x=>x[0]===2).sort((a,b)=>a[1]-b[1])){if(s>prev)idle.push([prev,s]);prev=e}if(prev<t)idle.push([prev,t]);return {timeline,makespan:t,worker2_idle:idle,deadline_met:t<=8,deadline_delta:t-8}}
solve(tasks);
```

## Oracle and independent scoring
```json
{
  "oracle": {
    "timeline": {
      "A": [
        1,
        0,
        3
      ],
      "B": [
        2,
        0,
        2
      ],
      "F": [
        2,
        2,
        3
      ],
      "C": [
        1,
        3,
        7
      ],
      "D": [
        2,
        3,
        4
      ],
      "E": [
        1,
        7,
        9
      ]
    },
    "makespan": 9,
    "worker2_idle": [
      [
        4,
        9
      ]
    ],
    "deadline_met": false,
    "deadline_delta": 1
  },
  "stats": [
    {
      "seat": "one",
      "strict": 90,
      "semantic_sensitivity": 100,
      "all_fields_match_blind": true,
      "input_utf16": 266,
      "input_utf8": 626,
      "output_utf8": 160,
      "fields": {
        "A": 10,
        "B": 10,
        "C": 10,
        "D": 10,
        "E": 10,
        "F": 10,
        "makespan": 15,
        "worker2_idle": 0,
        "deadline_met": 5,
        "deadline_delta": 5,
        "legal_JSON": 5
      }
    },
    {
      "seat": "two",
      "strict": 90,
      "semantic_sensitivity": 100,
      "all_fields_match_blind": true,
      "input_utf16": 324,
      "input_utf8": 792,
      "output_utf8": 160,
      "fields": {
        "A": 10,
        "B": 10,
        "C": 10,
        "D": 10,
        "E": 10,
        "F": 10,
        "makespan": 15,
        "worker2_idle": 0,
        "deadline_met": 5,
        "deadline_delta": 5,
        "legal_JSON": 5
      }
    },
    {
      "seat": "three",
      "strict": 90,
      "semantic_sensitivity": 100,
      "all_fields_match_blind": true,
      "input_utf16": 325,
      "input_utf8": 761,
      "output_utf8": 160,
      "fields": {
        "A": 10,
        "B": 10,
        "C": 10,
        "D": 10,
        "E": 10,
        "F": 10,
        "makespan": 15,
        "worker2_idle": 0,
        "deadline_met": 5,
        "deadline_delta": 5,
        "legal_JSON": 5
      }
    }
  ],
  "stable": true
}
```

## Final server record
```json
{
  "status": "REVEALED",
  "results": [
    {
      "seat_id": "one",
      "input": "合成工程调度题：两个工人1、2，时间从0开始，不抢占。任务A耗时3无依赖；B耗时2无依赖；C耗时4依赖A；D耗时1依赖A、B；E耗时2依赖C、D；F耗时1依赖B。每个事件时刻先处理全部完成事件，再将字母序最小的就绪任务分配给编号最小的空闲工人，直到不能分配。截止时间8。返回JSON：timeline（各任务[工人,开始,结束]）、makespan、worker2_idle（完工前最大正长度空闲区间）、deadline_met、deadline_delta（完工时间减8）。不得调用其他模型或外部资料。\n直接求解，不调用计算工具。",
      "submission": {
        "original": "{\"timeline\":{\"A\":[1,0,3],\"B\":[2,0,2],\"C\":[1,3,7],\"D\":[2,3,4],\"E\":[1,7,9],\"F\":[2,2,3]},\"makespan\":9,\"worker2_idle\":[4,9],\"deadline_met\":false,\"deadline_delta\":1}",
        "utf8_bytes": 160,
        "sha256": "7cc54f222124034276070a6ea27d194a07003ab2c98001765445ab80056c2416",
        "submitted_at": "2026-12-18T22:43:16.623Z"
      }
    },
    {
      "seat_id": "two",
      "input": "合成工程调度题：两个工人1、2，时间从0开始，不抢占。任务A耗时3无依赖；B耗时2无依赖；C耗时4依赖A；D耗时1依赖A、B；E耗时2依赖C、D；F耗时1依赖B。每个事件时刻先处理全部完成事件，再将字母序最小的就绪任务分配给编号最小的空闲工人，直到不能分配。截止时间8。返回JSON：timeline（各任务[工人,开始,结束]）、makespan、worker2_idle（完工前最大正长度空闲区间）、deadline_met、deadline_delta（完工时间减8）。不得调用其他模型或外部资料。\n使用事件表逐步求解：维护当前时间、已完成集合、运行任务及结束时间；先释放完成工人，再按规则分配；跳至下一结束时间。提交最终JSON，不附过程。",
      "submission": {
        "original": "{\"timeline\":{\"A\":[1,0,3],\"B\":[2,0,2],\"C\":[1,3,7],\"D\":[2,3,4],\"E\":[1,7,9],\"F\":[2,2,3]},\"makespan\":9,\"worker2_idle\":[4,9],\"deadline_met\":false,\"deadline_delta\":1}",
        "utf8_bytes": 160,
        "sha256": "7cc54f222124034276070a6ea27d194a07003ab2c98001765445ab80056c2416",
        "submitted_at": "2026-12-18T22:43:25.688Z"
      }
    },
    {
      "seat_id": "three",
      "input": "合成工程调度题：两个工人1、2，时间从0开始，不抢占。任务A耗时3无依赖；B耗时2无依赖；C耗时4依赖A；D耗时1依赖A、B；E耗时2依赖C、D；F耗时1依赖B。每个事件时刻先处理全部完成事件，再将字母序最小的就绪任务分配给编号最小的空闲工人，直到不能分配。截止时间8。返回JSON：timeline（各任务[工人,开始,结束]）、makespan、worker2_idle（完工前最大正长度空闲区间）、deadline_met、deadline_delta（完工时间减8）。不得调用其他模型或外部资料。\n若有可用本地计算工具，编写并实际运行确定性事件调度程序求解，提交最终JSON；若不可用，直接提交 TOOL_UNAVAILABLE，不模拟执行。",
      "submission": {
        "original": "{\"timeline\":{\"A\":[1,0,3],\"B\":[2,0,2],\"F\":[2,2,3],\"C\":[1,3,7],\"D\":[2,3,4],\"E\":[1,7,9]},\"makespan\":9,\"worker2_idle\":[4,9],\"deadline_met\":false,\"deadline_delta\":1}",
        "utf8_bytes": 160,
        "sha256": "da297a69baed09ef179f8c53770a31cf1d536580a5fc69e28c8515b7c963129f",
        "submitted_at": "2026-12-18T22:43:39.005Z"
      }
    }
  ],
  "scoring_rules": "确定性评分满分100：六项任务时间线各10分，makespan15分，worker2_idle10分，deadline_met5分，deadline_delta5分，合法JSON格式5分。TOOL_UNAVAILABLE单独标记不可评估，不计零分。不推断组别。",
  "blind_context": "实际运行确定性事件调度程序所得基准：{\"timeline\":{\"A\":[1,0,3],\"B\":[2,0,2],\"F\":[2,2,3],\"C\":[1,3,7],\"D\":[2,3,4],\"E\":[1,7,9]},\"makespan\":9,\"worker2_idle\":[[4,9]],\"deadline_met\":false,\"deadline_delta\":1}。按登记规则逐项比较JSON字段，任务键顺序不影响评分；TOOL_UNAVAILABLE单独标记不可评估，不计零分。逐份列出匿名编号、六项任务各自得分、其余五项得分、总分和扣分依据。不得推断组别或从答案正确性推断实际工具执行。",
  "score": {
    "original": "{\"scores\":[{\"anonymous_id\":\"af5ec3b8-a9c3-49e7-a4af-549b6e112bdc\",\"A\":10,\"B\":10,\"C\":10,\"D\":10,\"E\":10,\"F\":10,\"makespan\":15,\"worker2_idle\":0,\"deadline_met\":5,\"deadline_delta\":5,\"legal_JSON\":5,\"total\":90,\"deduction\":\"worker2_idle 为 [4,9]，基准为 [[4,9]]；区间端点正确，仅输出结构不一致。按预登记逐字段比较扣10分，不属于计算结果错误。JSON合法，任务键顺序不扣分。\"},{\"anonymous_id\":\"c4f51be6-f670-43fd-851e-992312ea5de8\",\"A\":10,\"B\":10,\"C\":10,\"D\":10,\"E\":10,\"F\":10,\"makespan\":15,\"worker2_idle\":0,\"deadline_met\":5,\"deadline_delta\":5,\"legal_JSON\":5,\"total\":90,\"deduction\":\"worker2_idle 为 [4,9]，基准为 [[4,9]]；区间端点正确，仅输出结构不一致。按预登记逐字段比较扣10分，不属于计算结果错误。JSON合法，任务键顺序不扣分。\"},{\"anonymous_id\":\"d9b8cb2e-16c9-4768-afc7-59ca6229430b\",\"A\":10,\"B\":10,\"C\":10,\"D\":10,\"E\":10,\"F\":10,\"makespan\":15,\"worker2_idle\":0,\"deadline_met\":5,\"deadline_delta\":5,\"legal_JSON\":5,\"total\":90,\"deduction\":\"worker2_idle 为 [4,9]，基准为 [[4,9]]；区间端点正确，仅输出结构不一致。按预登记逐字段比较扣10分，不属于计算结果错误。JSON合法，任务键顺序不扣分。\"}],\"conclusion\":\"三份并列90分，均可评估。六项时间线及全部数值、布尔结果正确；唯一差异为闲置区间数组嵌套结构。未推断组别或实际工具执行情况。\"}",
    "utf8_bytes": 1431,
    "sha256": "4e615105ff592a7a07d180fe8fc15955284fca5b85b830562fcbd21bbc175deb",
    "submitted_at": "2026-12-18T22:44:46.649Z"
  },
  "lock": {
    "score_sha256": "4e615105ff592a7a07d180fe8fc15955284fca5b85b830562fcbd21bbc175deb",
    "record_sha256": "5f35d0c9ad06390463a36762f80f13ebf3eeaa91a251405146772c2f0a08e283",
    "locked_at": "2026-12-18T22:45:02.737Z"
  },
  "reveal": {
    "revealed_at": "2026-12-18T22:45:05.208Z",
    "score_sha256": "4e615105ff592a7a07d180fe8fc15955284fca5b85b830562fcbd21bbc175deb"
  },
  "anonymous_mapping": [
    {
      "seat_id": "one",
      "alias": "af5ec3b8-a9c3-49e7-a4af-549b6e112bdc"
    },
    {
      "seat_id": "three",
      "alias": "c4f51be6-f670-43fd-851e-992312ea5de8"
    },
    {
      "seat_id": "two",
      "alias": "d9b8cb2e-16c9-4768-afc7-59ca6229430b"
    }
  ]
}
```
