"""Non-publishing read-only provenance regression; does not invoke witness main."""
import os
from pathlib import Path
import re
import sys

import check_fixed_offline_delivery_kit_112 as driver

BRANCH = "refs/heads/work/w14-nonpublishing-kit-pin-regression-115"
TOOLING = "c8ec97fb3548548e64733e0c0ef78e18a1836ae1"
OUTER = "dab1697e9a6bc5b3f4bc1c24c44e370fdc4e8c47f8d90128c6be5e96da184f75"


def main():
    execution = os.environ.get("GITHUB_SHA","")
    driver.need(os.environ.get("GITHUB_REF")==BRANCH and os.name!="nt"
                and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
                and not os.environ.get("DF116_APPROVED_CHANNEL")
                and re.fullmatch(r"[0-9a-f]{40}",execution) and execution!=TOOLING,
                "REGRESSION_ACTUAL_HOST_SCOPE")
    kit,scratch=map(Path,sys.argv[1:])
    driver.need(kit.is_absolute() and scratch.is_absolute(),"REGRESSION_PATH_SCOPE")
    expected=dict(GITHUB_SHA=execution,GITHUB_REF="refs/heads/work/w09-one-synthetic-model-handoff-116",
                  DF116_APPROVED_CHANNEL="ONE_PUBLIC_SYNTHETIC_OUTPUT")

    def select(changes=(), *, windows=True):
        return driver.expected_kit_source({**expected,**dict(changes)},windows=windows)

    def unpack(target, pin, outer=OUTER):
        return driver.unpack(kit,outer,driver.INNER_PIN,driver.INSTALLER_PIN,scratch/target,
                             expected_kit_source_commit=pin)

    def reject(reason, name, call):
        driver.diagnostic_attempt(reason,call)
        driver.need(not os.path.lexists(scratch/name),"REFUSAL_MUST_NOT_STAGE")

    tooling=select()
    driver.need(tooling==TOOLING and tooling!=execution,"EXACT_SEPARATE_TOOLING")
    reject("MANIFEST_INFORMATION_MATCH","bad-tooling",lambda:unpack("bad-tooling",execution))
    reject("EXPECTED_KIT_SOURCE_COMMIT","bad-format",lambda:unpack("bad-format",tooling[:-1]))
    reject("EXPECTED_KIT_SOURCE_COMMIT","missing-expected",lambda:unpack("missing-expected",None))
    wrong_outer=("a" if OUTER[0]!="a" else "f")+OUTER[1:]
    reject("EXTERNAL_OUTER_PIN","bad-input",lambda:unpack("bad-input",tooling,wrong_outer))
    reject("HOST_SOURCE_SHA","bad-execution",lambda:select({"GITHUB_SHA":execution[:-1]}))
    reject("APPROVED_116_CHANNEL_SCOPE","wrong-branch",lambda:select({"GITHUB_REF":BRANCH}))
    reject("APPROVED_116_CHANNEL_SCOPE","wrong-channel",lambda:select({"DF116_APPROVED_CHANNEL":""}))
    reject("APPROVED_116_CHANNEL_SCOPE","non-windows",lambda:select(windows=False))
    driver.need(unpack("exact-distinct",tooling)["kit_members"]==4,"DISTINCT_EXE_TOOLING_ACTUAL_UNPACK")
    for suffix,branch in (("112","refs/heads/work/w14-fixed-offline-delivery-kit-112"),
                          ("113","refs/heads/work/w09-model-first-local-continuation-witness-113")):
        pin=select({"GITHUB_REF":branch,"DF116_APPROVED_CHANNEL":"","GITHUB_SHA":TOOLING},windows=False)
        driver.need(pin==TOOLING and unpack("legacy"+suffix,pin)["kit_members"]==4,"LEGACY_MATCHING_HEAD")
        reject("MANIFEST_INFORMATION_MATCH","legacy-wrong"+suffix,lambda:unpack("legacy-wrong"+suffix,
            select({"GITHUB_REF":branch,"DF116_APPROVED_CHANNEL":""},windows=False)))
    print("DF115_KIT_PIN_REGRESSION_PASS exact_distinct=1 legacy=2 negatives=10 publication=0")


if __name__=="__main__":
    try:
        main()
    except (driver.Hold,OSError,ValueError,KeyError,TypeError) as exc:
        print("DF115_KIT_PIN_REGRESSION_HOLD:"+type(exc).__name__,file=sys.stderr)
        raise SystemExit(2)
