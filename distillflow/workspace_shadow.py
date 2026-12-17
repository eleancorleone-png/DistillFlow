"""Observe-only shadow comparison; never a runnable plan or feedback policy."""
from ._ollama import require


def compare(row, value, *, ignore=False):
    """The caller binds a live verified observation; no source or result import."""
    require(type(value) is int and value in (4, 6) and type(ignore) is bool, "SHADOW_INPUT")
    preview = dict(schema="DF.W13.STABLE_PREVIEW/1", rule="stable-observe-v1", input=value,
                   target="logic.py", symbol="half", goal="预览所选输入的后续验证安排",
                   hard_constraints=["必须保留完整固定测试策略", "仅预览，不执行、不应用、不授权"],
                   steps=["整理所选输入的观测证据", "保留全部固定测试供未来单独批准"],
                   execution="NOT_RUN")
    shadow = dict(schema="DF.W13.SHADOW_COMPARISON/1", rule="verified-observation-shadow-v1",
                  status="SHADOW_IGNORED" if ignore else "NOT_APPLICABLE",
                  applied=False, execution="NOT_RUN", authorized_dispatch=False,
                  difference=None, observation=None,
                  reason="操作者忽略影子" if ignore else "本次已核验的输入为 4、5；不能套用到 6")
    if not ignore and value == 4:
        require(row["status"] == "VERIFIED", "SHADOW_VERDICT")
        first = row["result"]["results"][0]
        require(first["passed"] is True and type(first["observed"]) is int, "SHADOW_OBSERVATION")
        shadow.update(status="SHADOW_DIFFERENCE",
                      observation=dict(input=value, observed=first["observed"], arm="isolated_candidate"),
                      difference=dict(member=0, before=preview["steps"][0],
                                      after="对照同次已核验的候选观测值 " + str(first["observed"])),
                      reason="只对整理证据步骤提出影子建议；不更改实际计划或验证要求")
    return preview, shadow
