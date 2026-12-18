# AER-CAR-001-R2

PASS_BOUNDED_POSITIVE_INTEGRITY. Same controller chat used all authorized synthetic seats; no independent reviewer claim. Both exact duplicate submissions returned duplicate=true with unchanged original receipt and timestamp. Blind claim returned anonymous IDs, originals, rubric and context, no explicit mapping or raw inputs. Fixture text itself signals seat identity; not a cognitive isolation test. Lock and reveal hashes consistent. Python hashlib independently matched UTF-8 lengths and SHA-256 for both R2 answers and score, and retrospectively R1 answer and score. Whole-record hash not independently reconstructed. Negative access, changed duplicate, premature reveal and post-lock change tests NOT_RUN. No additional Dot, paid API, or separate chats. First submission to reveal 22.346 s. Public sanitized final readback follows.

```json
{
  "status": "REVEALED",
  "results": [
    {
      "seat_id": "one",
      "input": "合成完整性验证：返回固定文本 R2-ONE-20261219。不要添加其他文字。",
      "submission": {
        "original": "R2-ONE-20261219",
        "utf8_bytes": 15,
        "sha256": "5836368ad3e1f9f91d432dd02480363c89192804b0f0bb638cd99e5b64b11bec",
        "submitted_at": "2026-12-18T22:27:19.152Z"
      }
    },
    {
      "seat_id": "two",
      "input": "合成完整性验证：返回固定文本 R2-TWO-20261219。不要添加其他文字。",
      "submission": {
        "original": "R2-TWO-20261219",
        "utf8_bytes": 15,
        "sha256": "ae5d48ce12150400135c62752ef1e19ab822830671a78b8fb1c0f69b06dcbbe1",
        "submitted_at": "2026-12-18T22:27:23.311Z"
      }
    }
  ],
  "scoring_rules": "每份回答与对应的合成事实基准一致则10分，否则0分。仅使用匿名编号评分。",
  "blind_context": "两份有效合成回答分别为 R2-ONE-20261219 和 R2-TWO-20261219；每份匹配任一有效文本得10分。",
  "score": {
    "original": "{\"2a95aa6c-3b13-47e0-bbaf-8cf0a1f02574\":10,\"57a91cf8-3611-4764-ba0e-325034ce1aa2\":10}",
    "utf8_bytes": 85,
    "sha256": "faaaaaddc16bfe6a65774c11f45d1fe8af89db072ddaa02ddaae566a6ec12480",
    "submitted_at": "2026-12-18T22:27:36.907Z"
  },
  "lock": {
    "score_sha256": "faaaaaddc16bfe6a65774c11f45d1fe8af89db072ddaa02ddaae566a6ec12480",
    "record_sha256": "4029f0d5f5e21f9dedff48b8941bfad3ceaaa7b25a34c121107787786ecf1704",
    "locked_at": "2026-12-18T22:27:39.153Z"
  },
  "reveal": {
    "revealed_at": "2026-12-18T22:27:41.498Z",
    "score_sha256": "faaaaaddc16bfe6a65774c11f45d1fe8af89db072ddaa02ddaae566a6ec12480"
  },
  "anonymous_mapping": [
    {
      "seat_id": "two",
      "alias": "2a95aa6c-3b13-47e0-bbaf-8cf0a1f02574"
    },
    {
      "seat_id": "one",
      "alias": "57a91cf8-3611-4764-ba0e-325034ce1aa2"
    }
  ]
}
```
